// CAM5 uses only the retail 2 MiB bus. No input packet or texture survives
// through the launcher. Each contiguous range is opened by its current owner.
namespace movie=marcus::movie;
namespace walk=marcus::walk;
namespace audio=marcus::stepsAudio;
namespace pose=walk::preload;
constexpr unsigned interval=80,blocks=(handoffTick+interval-1)/interval;
constexpr unsigned window=64*1024, ringBytes=64*1024, scoreStep=33792;
constexpr unsigned movieBytes=704*1024, actorSpace=272*1024;
constexpr unsigned roomBytes=walk::yard::room::bytes;
constexpr unsigned companion=walk::dom::bytes+walk::obs::capacity*sizeof(walk::obs::Input);
constexpr unsigned playBytes=pose::slot+roomBytes+companion;
constexpr unsigned replyStart=15, replyStep=32*1024;
using CinemaPackets=movie::yard::room::FramePair;
using GamePackets=walk::yard::room::FramePair;
constexpr unsigned frameBytes=sizeof(CinemaPackets)>sizeof(GamePackets)?sizeof(CinemaPackets):sizeof(GamePackets);
constexpr unsigned motionBase=actorSpace+playBytes;
constexpr unsigned frameBase=motionBase+2*window;
constexpr unsigned scoreBase=frameBase+frameBytes;
constexpr unsigned workspace=scoreBase+audio::scoreBytes;
static_assert(motionBase%4==0 && frameBase%alignof(CinemaPackets)==0 && frameBase%alignof(GamePackets)==0);
static_assert(actorSpace>roomBytes && 2*window==2*audio::scoreBytes);
static_assert(blocks==21 && scoreStep%256==0 && playBytes==831632);
struct Layout {
    unsigned magic,graphics,music,movie,bank,replies,score,play,hall;
    unsigned motion[blocks];
} layout{};
static_assert(sizeof(layout)==120);
uint8_t *front=nullptr,*arena=nullptr,*motion=nullptr;
unsigned* ring=nullptr;
unsigned frontIndex=0,frontRead=0,sceneRead=0,playRead=0,hallRead=0;
unsigned musicSector,sceneSector,timelineSector,hallSector,initialBytes,timelineBytes;
unsigned lengths[2]{},bar[2]{},bound=0,ready=0,holds=0,audioWait=0;
bool closing=false,timelineDone=false,readingHall=false,hallReady=false;
bool frozen(){return phase==Present || phase==Release || phase==Scene || phase==Closing || phase==Audio;}
unsigned sectors(unsigned bytes){return (bytes+sector-1)/sector;}
bool open(unsigned lba,unsigned bytes){
    return ring && cd.Closed() && cd.Open(lba,bytes,ring,ringBytes,2);
}
bool validate(){
    if(layout.magic!=0x354d4143 || layout.graphics!=menu::frontBytes() ||
       layout.music<65536 || layout.music>2*1024*1024 || layout.music%16 ||
       layout.movie!=movieBytes || layout.bank<=sizeof(audio::Bank) ||
       layout.bank>audio::limit-audio::base+sizeof(audio::Bank) ||
       !layout.replies || layout.replies>layout.bank-sizeof(audio::Bank) ||
       layout.score<audio::scoreBytes+(blocks-1)*scoreStep || layout.score>audio::bytes ||
       (layout.replies|layout.score)%16 || layout.play!=playBytes || layout.hall!=roomBytes)return false;
    for(auto n:layout.motion)if(n<=44 || n>window || n%4)return false;
    initialBytes=layout.movie+layout.bank+audio::scoreBytes+layout.motion[0];
    timelineBytes=layout.play+layout.replies+layout.score-audio::scoreBytes;
    for(unsigned i=1;i<blocks;++i)timelineBytes+=layout.motion[i];
    musicSector=range.FirstSector+1+sectors(layout.graphics);
    sceneSector=musicSector+sectors(layout.music);
    timelineSector=sceneSector+sectors(initialBytes);
    hallSector=timelineSector+sectors(timelineBytes);
    return initialBytes<=scoreBase && (hallSector-range.FirstSector)*sector+layout.hall==range.ByteLength;
}

#include "motion_blocks.inc"

// Keep the two-row actor caches alongside the remaining models. The uploaded
// pages and old font area can now receive a completely independent room.
void contractMovie(){
    auto& pool=movie::pool;
    const unsigned cache=movieBytes-pool.capacity;
    check(cache<actorSpace && pool.used<=actorSpace-cache);
    pool.capacity=actorSpace-cache;
    for(unsigned i=0;i<movie::count;++i){
        auto*& rows=movie::trackRows[i];
        if(!rows)continue;
        rows=reinterpret_cast<int16_t*>(reinterpret_cast<uint8_t*>(rows)-(movieBytes-actorSpace));
    }
    // The decoders have not bound a single row yet.
    ramsyscall_printf("ENG_RESIZE actors=%u cache=%u returned=%u\n",pool.used,cache,movieBytes-actorSpace);
}

void enter(psyqo::GPU& gpu){
    gpu.waitChainIdle();
    auto* bank=arena+movieBytes;
    const auto& header=*reinterpret_cast<const audio::Bank*>(bank);
    if(header.size+sizeof(header)!=layout.bank || header.choice!=layout.replies ||
       header.stream!=layout.score){fail("BANK");return;}
    movie::load(gpu,{arena,movieBytes},0);
    contractMovie();
    audio::load(bank,arena+scoreBase,layout.bank);
    metrics::spuBytes=audio::spuLive;
    motion=arena+motionBase;
    __builtin_memmove(motion,bank+layout.bank+audio::scoreBytes,layout.motion[0]);
    lengths[0]=layout.motion[0];
    ready=1;
    audio::staging={arena+frameBase,0,frameBytes};
    marcus::reserveMovieFrames();
    if(!open(timelineSector,timelineBytes)){fail("TIMELINE_OPEN");return;}
    check(menu::flow.OpeningReady());
    menu::play();
    ramsyscall_printf("ENG_PAD opening analog=%u frame=%u parity=%u\n",unsigned(analog),seq+1,gpu.getParity()&1);
    movie::cursor=-1;
    movie::pulse=false;
    movie::info=marcus::info=menu::settings.fps;
    phase=Opening;
    pending=sim.Previous=0;
    acc=2;
    previous=gpu.getFrameCount();
    ramsyscall_printf("ENG_CAMPAIGN opening bytes=%u difficulty=%d\n",sceneRead,menu::flow.difficulty);
    ramsyscall_printf("ENG_CAMPAIGN play_start tick=0 bytes=0 lba=%u size=%u\n",timelineSector,layout.play);
}

// One sequential read. Fetch at most one future motion window. The CD ring
// supplies backpressure while the SPU or an active pose owns its destination.
unsigned slot=1,motionRead=0;
bool receiveScore(unsigned limit){
    if(audio::received==limit)return true;
    const unsigned room=audio::scoreCapacity-(audio::received-audio::queued);
    const unsigned pos=audio::received%audio::scoreCapacity;
    unsigned end=audio::received+room;
    if(end>limit)end=limit;
    unsigned offset=pos;
    const unsigned stop=pos+end-audio::received;
    read(const_cast<uint8_t*>(audio::source),offset,stop<audio::scoreCapacity?stop:audio::scoreCapacity);
    audio::received+=offset-pos;
    return audio::received==limit;
}
bool receiveReplies(unsigned limit){
    if(audio::loaded==limit)return true;
    alignas(16) static uint8_t transfer[2048];
    unsigned count=limit-audio::loaded;
    if(count>sizeof(transfer))count=sizeof(transfer);
    const unsigned available=audio::replySpace();
    if(count>available)count=available;
    if(count && cd.Read(transfer,count))audio::putReply(transfer,count);
    return audio::loaded==limit;
}
void streamTimeline(){
    if(timelineDone)return;
    cd.Pump();
    if(cd.Failed()){fail("TIMELINE_CD");return;}
    if(slot<blocks){
        if(bound<slot)return;
        if(!receiveScore(audio::scoreBytes+slot*scoreStep))return;
        if(ready==slot){
            read(motion+(slot&1)*window,motionRead,layout.motion[slot]);
            if(motionRead!=layout.motion[slot])return;
            lengths[slot&1]=motionRead;
            ++ready;
            motionRead=0;
        }
        if(playRead<playBytes){
            const unsigned end=slot*window<playBytes?slot*window:playBytes;
            read(arena+actorSpace,playRead,end);
            if(playRead!=end)return;
            if(playRead==playBytes){
                marcus::gameplay={arena+actorSpace,playBytes};
                marcus::gameOffset=0;
                pose::begin(marcus::gameplay.Data,playBytes);
                check(menu::flow.GameplayReady());
                ramsyscall_printf("ENG_CAMPAIGN play_ready tick=%d bytes=%u transferred=%u safe=%u wait=%u\n",
                                  movie::cursor,playRead,cd.Transferred(),playBytes,holds);
            }
        }
        if(slot>=replyStart){
            unsigned end=(slot-replyStart+1)*replyStep;
            if(end>layout.replies || slot==blocks-1)end=layout.replies;
            if(!receiveReplies(end))return;
        }
        ++slot;
        return;
    }
    if(!closing){
        if(!receiveScore(layout.score))return;
        if(cd.Transferred()!=sectors(timelineBytes)*sector){fail("TIMELINE_SIZE");return;}
        cd.Close();
        closing=true;
    }
    if(cd.Closed()){
        closing=false;
        timelineDone=true;
        ramsyscall_printf("ENG_TIMELINE bytes=%u transferred=%u replies=%u score=%u holds=%u\n",
                          timelineBytes,cd.Transferred(),audio::loaded,audio::received,holds);
    }
}

void streamHall(){
    namespace path=walk::path;
    if(hallReady || path::route!=path::Combat)return;
    if(!readingHall){
        if(!open(hallSector,roomBytes)){fail("HALL_OPEN");return;}
        readingHall=true;
        ramsyscall_printf("ENG_CAMPAIGN hall_start tick=%u bytes=0 lba=%u size=%u\n",
                          replayTick,hallSector,roomBytes);
    }
    cd.Pump();
    if(cd.Failed()){fail("HALL_CD");return;}
    if(!closing){
        read(arena,hallRead,roomBytes);
        if(hallRead==roomBytes){closing=true;cd.Close();}
    }
    if(closing && cd.Closed()){
        hallReady=true;
        ramsyscall_printf("ENG_CAMPAIGN hall_ready tick=%u bytes=%u transferred=%u\n",
                          replayTick,hallRead,cd.Transferred());
    }
}

bool canTick(){
    namespace path=walk::path;
    if(marcus::playingNow){
        return path::route!=path::Combat || !path::done || hallReady;
    }
    const int next=movie::cursor+1;
    const bool change=bound<blocks && next>=int(bound*interval);
    if((change && ready==bound) || !menu::flow.CanAdvance(next,handoffTick) ||
       (next==handoffTick && audio::loaded!=layout.replies)){
        ++holds;
        audio::collect();
        audio::fill();
        return false;
    }
    if(change){
        if(!bindMotion(bound)){fail("MOTION");return false;}
        ++bound;
    }
    return true;
}

void gameplay(){
    if(motion){
        // A second use for the returned pose windows. Extend the score queue
        // so the drive is idle before the player can choose the combat route.
        check(ready==blocks && bound==blocks && audio::scoreCapacity==window);
        __builtin_memcpy(motion,audio::source,window);
        __builtin_memcpy(motion+window,audio::source,window);
        audio::source=motion;
        audio::scoreCapacity=2*window;
        motion=nullptr;
        ramsyscall_printf("ENG_MOTION blocks=%u returned=%u holds=%u\n",bound,2*window,holds);
    }
    if(timelineDone)streamHall();
}

void memory(){
    const char* name="menu";
    unsigned group=0,live=0,intro=0,game=0;
    metrics::reusableBytes=0;
    if(arena){
        if(!inGame()){
            name="loading";
            group=1;
            live=intro=sceneRead;
        }else{
            game=playRead;
            if(!marcus::playingNow){
                name="opening";
                group=2;
                intro=movie::pool.used+actorSpace-movie::pool.capacity+2*window;
            }else{
                name="gameplay";
                group=3;
                constexpr unsigned pixels=32+2*(512+192*384);
                constexpr unsigned domPixels=32+2*64*120;
                game-=marcus::reclaimedGameplay()+pixels+2*domPixels;
                game+=hallRead;
                if(walk::yard::room::mode==8)game-=roomBytes+walk::dom::bytes-2*domPixels;
            }
            live=intro+game+audio::staging.used+audio::received-audio::queued;
        }
        check(live<=workspace);
        metrics::reusableBytes=workspace-live;
    }else if(front)live=menu::largestLayer();
    else if(menu::commands)live=sizeof(menu::MenuBatch);
    unsigned sp;
    asm volatile("move %0, $sp" : "=r"(sp));
    unsigned heap=reinterpret_cast<unsigned>(psyqo_heap_end());
    if(!heap)heap=reinterpret_cast<unsigned>(&__heap_start);
    const unsigned stack=reinterpret_cast<unsigned>(&__ram_top)-sp;
    check(heap<sp);
    const unsigned reserved=heap-0x80000000u+stack;
    const unsigned ram=reserved-0x10000-metrics::reusableBytes;
    static unsigned last=~0u,peak=0,top=0;
    if(last!=group || ram>=peak+128*1024 || (group==1 && sceneRead==initialBytes && ram>peak)){
        ramsyscall_printf("ENG_RESIDENCY phase=%s tick=%u ram=%u live=%u opening=%u gameplay=%u\n",
                          name,replayTick,ram,live,intro,game);
        last=group;
        peak=ram;
    }
    if(reserved>top){
        if(reserved-top>4096)ramsyscall_printf("ENG_RETAIL_HEAP used=%u free=%u stack=%u workspace=%u\n",
                                              reserved,sp-heap,stack,arena?workspace:0);
        top=reserved;
    }
    static bool reported=false;
    if(!reported && marcus::playingNow && walk::obs::frame>=walk::obs::ticks){
        reported=true;
        ramsyscall_printf("ENG_RETAIL_PEAK used=%u free=%u\n",top,2*1024*1024-top);
    }
}

void paintBar(psyqo::GPU& gpu){
    const unsigned width=sceneRead*132/initialBytes;
    auto& last=bar[gpu.getParity()&1];
    if(width==last)return;
    check(width>last && width<=132);
    check(Ps1FrozenFrame::Fill(gpu,94+last,186,width-last,2,0xbfae9e));
    last=width;
}

void loadScene(psyqo::GPU& gpu){
    cd.Pump();
    if(cd.Failed()){fail("LOAD_CD");return;}
    if(phase==Present){
        // The selected loading frame is now visible, including its HUD.
        Ps1FrozenFrame::Mirror(gpu);
        ramsyscall_printf("ENG_FREEZE frame=%u width=320 height=240 parity=%u\n",seq,gpu.getParity()&1);
        menu::music::report("handoff");
        menu::music::stream.Close();
        menu::music::disc=nullptr;
        psyqo::SPU::silenceChannels(0x3f0000);
        metrics::spuBytes-=menu::cues::bank.ResidentBytes()+Ps1HvidAudio::RingBytes;
        menu::cues::bank={};
        delete menu::commands;
        menu::commands=nullptr;
        metrics::sceneVram=0;
        phase=Release;
    }
    if(phase==Release){
        if(!cd.Closed())return;
        const unsigned ui=(front?menu::largestLayer():0)+(menu::commands?sizeof(menu::MenuBatch):0);
        const unsigned spu=metrics::spuBytes-0xc000;
        ramsyscall_printf("ENG_MENU_RELEASE ram=%u vram=%u spu=%u dma=%u scene=%u\n",
                          ui,metrics::sceneVram,spu,cd.WorkspaceBytes(),sceneRead);
        if(ui || metrics::sceneVram || spu || menu::cues::bank.ResidentBytes() ||
           menu::music::disc || cd.WorkspaceBytes() || sceneRead){fail("RELEASE");return;}
        arena=static_cast<uint8_t*>(psyqo_malloc(workspace));
        if(!arena){fail("WORKSPACE");return;}
        ramsyscall_printf("ENG_CAMPAIGN read_start difficulty=%d bytes=%u lba=%u size=%u\n",
                          menu::flow.difficulty,sceneRead,sceneSector,initialBytes);
        if(!open(sceneSector,initialBytes)){fail("SCENE");return;}
        phase=Scene;
    }
    if(phase==Scene){
        read(arena,sceneRead,initialBytes);
        if(sceneRead==initialBytes){
            ramsyscall_printf("ENG_CAMPAIGN read_end bytes=%u transferred=%u\n",sceneRead,cd.Transferred());
            if(cd.Transferred()!=sectors(initialBytes)*sector){fail("INITIAL_SIZE");return;}
            cd.Close();
            phase=Closing;
        }
    }
    paintBar(gpu);
    if(phase==Closing && cd.Closed() && bar[0]==132 && bar[1]==132){
        ramsyscall_printf("ENG_PROGRESS a=%u b=%u read=%u\n",bar[0],bar[1],sceneRead);
        phase=Audio;
        return;
    }
    if(phase==Audio){
        if(audio::bed.Open()){
            ramsyscall_printf("ENG_CAMPAIGN audio_wait=%u\n",audioWait);
            enter(gpu);
        }else if(++audioWait>=60)fail("SPU");
    }
}

void loadMenu(psyqo::GPU& gpu){
    if(phase==Locate){
        if(iso.BeginFind(&layout,"ASSETS.BIN;1"))phase=Directory;
        return;
    }
    if(phase==Directory){
        bool error=false;
        if(!iso.PollFind(&layout,range,error))return;
        iso.Consume(&layout);
        ring=static_cast<unsigned*>(psyqo_malloc(ringBytes));
        if(error || range.ByteLength<=sector || !open(range.FirstSector,sector)){fail("ISO");return;}
        ramsyscall_printf("ENG_CAMPAIGN assets lba=%u bytes=%u\n",range.FirstSector,range.ByteLength);
        phase=Header;
    }
    cd.Pump();
    if(cd.Failed()){fail("MENU_CD");return;}
    if(phase==Header){
        if(!cd.Read(&layout,sizeof(layout)))return;
        if(!validate()){fail("SIZE");return;}
        cd.Close();
        phase=CloseHeader;
    }
    if(phase==CloseHeader && cd.Closed()){
        gpu.waitChainIdle();
        metrics::sceneVram=0;
        front=static_cast<uint8_t*>(psyqo_malloc(menu::largestLayer()));
        if(!front || !open(range.FirstSector+1,layout.graphics)){fail("ART");return;}
        phase=Front;
    }
    if(phase==Front){
        const unsigned size=menu::layerBytes(frontIndex);
        read(front,frontRead,size);
        if(frontRead<size)return;
        menu::uploadLayer(gpu,frontIndex,front);
        frontRead=0;
        if(++frontIndex<=menu::layerCount)return;
        cd.Close();
        psyqo_free(front);
        front=nullptr;
        ramsyscall_printf("ENG_MENU_ART bytes=%u staging=%u vram=%u spu=%u\n",
                          layout.graphics,menu::largestLayer(),metrics::sceneVram,menu::cues::bank.ResidentBytes());
        phase=CloseFront;
    }
    if(phase==CloseFront && cd.Closed()){
        if(!open(musicSector,layout.music)){fail("SONG");return;}
        phase=Song;
    }
    if(phase==Song && cd.Available()>=Ps1HvidAudio::RingBytes){
        menu::commands=new menu::MenuBatch;
        menu::music::start(cd,layout.music,menu::settings.music);
        previous=gpu.getFrameCount();
        ramsyscall_printf("ENG_CAMPAIGN menu_end lba=%u transferred=%u scene=%u\n",
                          range.FirstSector+1,sectors(layout.graphics)*sector+cd.Transferred(),sceneRead);
        ramsyscall_printf("ENG_MENU ready=1 page=0\n");
        phase=WaitChoice;
    }
    if(phase==WaitChoice && menu::flow.stage==menu::Flow::Loading){
        // The deferred GPU list was dispatched by this flip. Allow it to
        // reach scanout before copying to the other parity or releasing UI.
        cd.Close();
        phase=Present;
    }
}

bool frame(psyqo::GPU& gpu){
    if(inGame()){
        if(marcus::playingNow)gameplay();
        if(inGame())streamTimeline();
        if(inGame())return false;
    }
    if(phase==Logos || phase==Drain){showLogo(gpu);return true;}
    if(frozen())loadScene(gpu);
    else if(phase!=Failed)loadMenu(gpu);
    if(inGame() || phase==WaitChoice)return false;
    if(frozen()){
        // The ordinary GPU flip still changes parity. Advance the sequence
        // even on a bar-only frame so Begin can safely reuse either context
        // after an odd or even number of flips without a queued scene.
        ++seq;
        return true;
    }
    if(phase==Failed && !cd.Closed()){cd.Close();cd.Pump();}
    ctx=&buffers[gpu.getParity()&1];
    check(ctx->Begin(++seq));
    used=0;
    center(115,phase==Failed?"CD READ ERROR":"LOADING",ivory);
    check(ctx->Submit(gpu,{{.r=0,.g=0,.b=0}}));
    return true;
}
