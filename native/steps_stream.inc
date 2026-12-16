// The SPU3 bank stays in RAM. Delta rows, actor and rooms share one sequential CD.
// Each extent returns the drive and its borrowed ring before the next request.
namespace sceneCd {
namespace pose=walk::preload;
constexpr unsigned movieBytes=912*1024,tail=16*1024,roomBytes=walk::yard::room::bytes;
constexpr unsigned companion=walk::dom::bytes+walk::obs::capacity*sizeof(walk::obs::Input);
constexpr unsigned playBytes=walk::playerBytes+roomBytes+companion;
constexpr unsigned anchor=movieBytes-tail-playBytes;
constexpr unsigned ringBytes=64*1024;
constexpr unsigned interval=80,window=64*1024,blocks=(handoffTick+interval-1)/interval;
static_assert(ringBytes==window);
static_assert(playBytes+tail<movieBytes && anchor%4==0 && roomBytes==pose::readyPages*Ps1StreamPages::PageBytes);
static_assert(pose::slot<=walk::playerBytes+roomBytes);
enum Part { Companion, Player, Cell, Hall, Done };
constexpr unsigned output[]={companion,pose::slot,roomBytes,roomBytes};
constexpr unsigned offsets[]={walk::playerBytes+roomBytes,0,walk::playerBytes,walk::playerBytes};
// Load motion one interval ahead, interleaving larger assets at their
// earliest safe destinations. The final three reads follow the same order.
constexpr uint8_t order[]={4,5,Companion,6,7,8,9,10,11,12,13,14,15,16,17,18,
                           Player,19,20,21,22,23,24,Cell,Hall};
constexpr unsigned entries=sizeof(order);
static_assert(entries==Done+blocks);
struct Extent { unsigned bytes,length,digest; };
struct Directory { unsigned magic,lba; Extent extents[entries]; unsigned sectors,crc; };
static_assert(sizeof(Directory)==316);
Directory directory;
psyqo::CDRomDevice drive;
Ps1DiscStream cd{drive};
Ps1StreamPages pages;
unsigned part=Companion,sector,startField,holds=0,slot=0,active=0,ready=0,bound=0,boot=0;
int started;
uint8_t* motion=nullptr;
unsigned lengths[2]{};
uint8_t* work=nullptr;
uint8_t* page=nullptr;
unsigned borrowed=0;
uint8_t* destination=nullptr;
bool closing=false,failed=false;

void fail(unsigned reason){
    if(failed)return;
    failed=true;
    cd.Close();
    ramsyscall_printf("ENG_SCENE_ERROR part=%u reason=%u bytes=%u tick=%u\n",
                      active,reason,pages.OutputBytes(),replayTick);
}

// On error keep the ring and both scene buffers pinned while PSYQo drains.
void drain(){
    if(!cd.Closed())cd.Pump();
    static bool reported=false;
    if(cd.Closed() && !reported){
        reported=true;
        ramsyscall_printf("ENG_SCENE_CLOSED workspace=%u\n",cd.WorkspaceBytes());
    }
}

bool openExtent(unsigned id,const Extent& span){
    if(id>=Done)return span.bytes==span.length && span.length>44 &&
        pages.BeginDirect(span.length,window,span.digest);
    return span.length==output[id] && pages.Begin(span.bytes,span.length,span.digest);
}

void prepare(psyqo::GPU& gpu,const uint8_t* descriptor){
    __builtin_memcpy(&directory,descriptor,sizeof(directory));
    unsigned digest=~0u;
    for(unsigned i=0;i<sizeof(directory)-4;++i){
        digest^=descriptor[i];
        for(int j=0;j<8;++j)digest=(digest>>1)^(0xedb88320u & (0u-(digest&1u)));
    }
    unsigned count=0;
    for(unsigned i=0;i<entries;++i){
        const auto& span=directory.extents[i];
        const unsigned id=order[i];
        if(!openExtent(id,span)){fail(1);return;}
        count+=(span.bytes+2047)/2048;
    }
    if(directory.magic!=0x33444353 || directory.lba!=32 || directory.crc!=~digest ||
       count!=directory.sectors){fail(2);return;}
    auto& bank=stepsAudio::staging;
    if(2*window+Ps1StreamPages::PageBytes>bank.capacity-bank.used){fail(13);return;}
    motion=static_cast<uint8_t*>(bank.take(2*window));
    stepsAudio::reclaimRam();
    sector=directory.lba;
    drive.prepare();
    if(!drive.resetBlocking(gpu)){fail(3);return;}
    gameplay={movie::pool.base+anchor,playBytes};
    gameOffset=0;
    ramsyscall_printf("ENG_SCENE_DISC sectors=%u anchor=%u span=%u tail=%u ring=%u ram_audio=%u windows=%u\n",
                      count,anchor,playBytes,tail,ringBytes,stepsAudio::bank.stream,2*window);
}

#include "motion_blocks.inc"

bool due(int tick){
    if(slot==entries)return false;
    const unsigned id=order[slot];
    if(id>=Done){
        const unsigned index=id-Done;
        return !index || (bound==index && tick>=int((index-1)*interval));
    }
    // Never let a scene transfer clobber either an active window or an
    // already prefetched one. Bind the prefetched one first.
    if(bound!=ready)return false;
    switch(id){
        case Companion:return tick>=80;
        case Player:return tick>=1120;
        case Cell:return pose::index==pose::poseCount;
        default:return playingNow && tick>=handoffTick+60;
    }
}

void begin(int tick){
    const auto& span=directory.extents[slot];
    active=order[slot];
    unsigned pos;
    if(active>=Done){
        if(ready!=active-Done || ready!=bound){fail(14);return;}
        pos=(ready&1)*window;
        destination=motion+pos;
    }else{
        if(part!=active){fail(15);return;}
        pos=anchor+offsets[part];
        if(part!=Hall){
            // Only storage already returned by retire() may be overwritten.
            if(pos<movie::pool.used || pos+span.length>movie::pool.capacity){fail(4);return;}
            if(part==Companion)reservedSceneBytes=companion;
            if(part==Player)reservedSceneBytes=playBytes;
        }
        destination=const_cast<uint8_t*>(gameplay.Data)+offsets[part];
    }
    auto& staging=stepsAudio::staging;
    // The idle animation window is also the scene ring. A transfer must
    // finish before the next motion block can bind or either window can pop.
    // The hall opens after handoff and needs its own temporary ring.
    borrowed=active>=Done?0:Ps1StreamPages::PageBytes+(active==Hall?ringBytes:0);
    if(borrowed>staging.capacity-staging.used || !cd.Closed()){fail(5);return;}
    page=borrowed?static_cast<uint8_t*>(staging.take(borrowed)):nullptr;
    if(active>=Done)work=destination;
    else if(active==Hall)work=page+Ps1StreamPages::PageBytes;
    else work=motion+(ready&1)*window;
    if(!openExtent(active,span) ||
       !cd.Open(sector,span.bytes,reinterpret_cast<unsigned*>(work),ringBytes,2)){fail(6);return;}
    started=tick;
    startField=movie::device->getFrameCount();
    stepsAudio::reclaimRam();
    ramsyscall_printf("ENG_SCENE_BEGIN part=%u tick=%d lba=%u bytes=%u live_end=%u dst=%u queued=%u\n",
                      active,started,sector,span.bytes,movie::pool.used,pos,stepsAudio::queued);
}

void finish(int tick){
    const auto& span=directory.extents[slot];
    const unsigned expected=(span.bytes+2047)&~2047u;
    if(cd.Transferred()!=expected || cd.WorkspaceBytes()!=0 || pages.OutputBytes()!=span.length ||
       pages.Checksum()!=span.digest){fail(7);return;}
    if(active>=Done){
        lengths[ready&1]=span.length;
        ++ready;
    }else{
        if(part==Companion && __builtin_memcmp(destination,"DOM1",4)){fail(8);return;}
        if(part==Player)pose::begin(destination,playBytes);
        if(part==Cell || part==Hall){
            if(__builtin_memcmp(destination,"S01A",4) || destination[16]!=(part==Cell?6:8)){fail(9);return;}
            if(part==Cell)pose::roomIndex=pages.PageCount();
        }
        ++part;
    }
    if(borrowed)stepsAudio::staging.pop(page,borrowed);
    page=nullptr;
    work=nullptr;
    closing=false;
    sector+=expected/2048;
    ++slot;
    stepsAudio::reclaimRam();
    ramsyscall_printf("ENG_SCENE_READY part=%u tick=%d fields=%u output=%u pages=%u packed=%u dma=%u peak=%u stops=%u gap=%u transferred=%u holds=%u queued=%u\n",
        active,tick,movie::device->getFrameCount()-startField,pages.OutputBytes(),pages.PageCount(),
        pages.PackedCount(),cd.DmaTicks(),cd.PeakBytes(),cd.FullStops(),cd.WorstGap(),cd.Transferred(),
        holds,stepsAudio::queued);
}

void pump(int tick){
    cd.Pump();
    if(cd.Failed()){fail(10);return;}
    if(movie::device->getFrameCount()-startField>480){fail(11);return;}
    for(unsigned i=0;i<2 && !closing;++i){
        const auto result=active>=Done?pages.PollDirect(cd,work):pages.Poll(cd,destination,page);
        if(result==Ps1StreamPages::Result::Pending)break;
        if(result==Ps1StreamPages::Result::Invalid){fail(12);return;}
        if(result==Ps1StreamPages::Result::Complete){
            closing=true;
            cd.Close();
        }
    }
    if(closing && cd.Closed())finish(tick);
}

#ifdef ENG_STEPS_LOAD
#include "../tests/ps1_memory/steps_load.inc"
#endif

// Transfer at most two pages per simulation step. On late input the clock
// never crosses a missing dependency. Keep servicing the independent SPU.
bool advance(){
    if(failed)return false;
    if(part==Done){
#ifdef ENG_STEPS_LOAD
        loadTest::tick();
#endif
        return !failed;
    }
    const int tick=playingNow?int(replayTick):movie::cursor;
    if(!work && due(tick))begin(tick);
    if(!failed && work)pump(tick);
    if(failed)return false;
    const bool change=bound<blocks && tick+1>=int(bound*interval);
    if((change && ready<=bound) || (part<=Player && tick>=pose::start-1) ||
       (part<=Cell && tick>=handoffTick-1) ||
       (part==Hall && playingNow && walk::path::route==walk::path::Combat && walk::path::done)){
        if(tick<0)++boot;
        else ++holds;
#ifndef ENG_STEPS_VERIFY
        stepsAudio::collect();
        stepsAudio::fill();
        stepsAudio::reclaimRam();
#endif
        return false;
    }
    if(change){
        if(!bindMotion(bound)){fail(16);return false;}
        ++bound;
    }
    return true;
}

// The opening GPU chain is idle. The actor, room buffer, companion and
// recorded inputs remain live inside the old opening, between two free spans.
void handoff(){
    check(!work && part==Hall && movie::pool.capacity==movieBytes && !movie::pool.used);
    check(bound==blocks && ready==blocks);
    stepsAudio::staging.pop(motion,2*window);
    motion=nullptr;
    ramsyscall_printf("ENG_MOTION blocks=%u returned=%u boot=%u holds=%u\n",bound,2*window,boot,holds);
    reservedSceneBytes=0;
    movie::pool.capacity=anchor;
    uploadedTextures={movie::pool.base+anchor+playBytes,0,tail};
}
} // namespace sceneCd
