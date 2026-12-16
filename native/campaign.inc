// One disc session, one GPU and one SPU. Only the active phase owns the CD.
namespace campaign {
namespace menu=development::menu;
using Status=Ps1HvidPlayer::Status;
enum Phase { Logos, Drain, Locate, Directory, Header, CloseHeader, Front, CloseFront, Song, WaitChoice, Present, Release, Scene, Closing, Audio, Opening, Failed };
Phase phase=Logos;
psyqo::CDRomDevice drive;
Ps1SdkDiscSectorReader iso{drive};
Ps1DiscStream cd{drive};
Ps1HvidPlayer* player;
constexpr const char* films[]={"EPIC.HVD","MGS.HVD"};
unsigned film=0;
Ps1DiscFileRange range{};
constexpr unsigned sector=2048;
#ifndef ENG_RETAIL_CAMPAIGN
struct Layout { unsigned magic,front,music,steps,play,hall; } layout{};
// The first 384 KiB hold the menu music tail. Near the end of the opening
// the first part of the walking data. Only consumed SPU input can extend it.
constexpr unsigned prefix=384*1024, movieBytes=1700*1024;
constexpr unsigned openingBytes=marcus::stepsAudio::bytes+movieBytes;
constexpr unsigned playBytes=1024*1024+160*1024+64*1024+28816;
constexpr unsigned hallBytes=marcus::walk::yard::room::bytes;
constexpr unsigned playerUpload=4*256*256*2;
constexpr unsigned roomUpload=32+2*(512+192*384);
constexpr unsigned domUpload=2*(32+2*64*120);
static_assert(hallBytes<=playerUpload);
unsigned hallSector=0,hallRead=0;
bool readingHall=false,closingHall=false,hallReady=false;
alignas(16) uint8_t arena[prefix+openingBytes];
auto* const tail=arena;
auto* const openingBase=arena+prefix;
unsigned playRead=0,playSector=0,waitFields=0;
bool requesting=false,closingPlay=false;
unsigned frontRead=0,sceneRead=0,audioWait=0;
bool menuReady=false;
unsigned sceneSector=0;
static_assert(openingBytes%sector==0 && playBytes==1306768);
bool frozen(){return false;}
#endif

bool inGame(){return menu::flow.stage==menu::Flow::Opening || menu::flow.stage==menu::Flow::Gameplay;}
void fail(const char* reason){
    ramsyscall_printf("ENG_CAMPAIGN error=%s phase=%u\n",reason,unsigned(phase));
    menu::flow.Fail();
    phase=Failed;
}
void start(psyqo::GPU& gpu){
    drive.prepare();
    player=new Ps1HvidPlayer(gpu,drive,iso);
    check(player->Open(films[film]));
    player->Play();
}
void showLogo(psyqo::GPU& gpu){
    gpu.clear();
    player->Update();
    if(phase==Logos && player->Width){
        metrics::sceneVram=player->Width*player->Height*2;
        metrics::spuBytes=0xc000+Ps1HvidAudio::RingBytes;
    }
    if(phase==Drain){
        if(!player->Idle())return;
        if(++film==2){
#ifdef ENG_RETAIL_CAMPAIGN
            delete player;
            player=nullptr;
#endif
            phase=Locate;
            return;
        }
        check(player->Open(films[film]));
        player->Play();
        phase=Logos;
        return;
    }
    if(player->State==Status::Faulted){fail(player->Error);return;}
    player->Present();
    if(player->State!=Status::Finished)return;
    ramsyscall_printf("ENG_CAMPAIGN film=%u last_frame=%u displayed=%u dropped=%u underruns=%u\n",
                      film,player->Frames,player->Displayed,player->Dropped,player->Underruns);
    ramsyscall_printf("ENG_FILM_PANEL film=%u fps10=%u\n",film,rate10);
    player->Close();
    metrics::sceneVram=0;
    metrics::spuBytes=0xc000;
    phase=Drain;
}
void read(uint8_t* dst,unsigned& offset,unsigned limit){
    unsigned bytes=cd.Available();
    if(bytes>16384)bytes=16384;
    if(bytes>limit-offset)bytes=limit-offset;
    if(bytes && cd.Read(dst+offset,bytes))offset+=bytes;
}

#ifdef ENG_RETAIL_CAMPAIGN
#include "campaign_retail.inc"
#else
// The front end is resident at the high end of the scene pool. The GPU
// and SPU own the images and effects once loaded. Only the song is live.
void preserveMusic(){
    namespace music=menu::music;
    const unsigned left=music::length-music::cursor;
    const unsigned first=left<prefix?left:prefix;
    __builtin_memcpy(tail,music::data+music::cursor,first);
    if(first<prefix)__builtin_memcpy(tail+first,music::data,prefix-first);
    music::data=tail;
    music::cursor=0;
    music::available=music::length=prefix;
    ramsyscall_printf("ENG_CAMPAIGN music_tail read=%u\n",sceneRead);
}
void enter(psyqo::GPU& gpu){
    gpu.waitChainIdle();
    metrics::sceneVram=0;
    metrics::spuBytes=0xc000;
    check(menu::flow.OpeningReady());
    menu::play();
    marcus::movie::load(gpu,{openingBase,layout.steps},marcus::stepsAudio::bytes);
    marcus::stepsAudio::load(openingBase);
    metrics::spuBytes=marcus::stepsAudio::spuLive;
    // The standalone replay waits for Triangle and emits eight sync fields.
    // Force the first game update on this field to submit frame zero.
    marcus::movie::cursor=-1;
    marcus::movie::pulse=false;
    marcus::movie::info=menu::settings.fps;
    marcus::info=menu::settings.fps;
    phase=Opening;
    pending=sim.Previous=0;
    acc=2;
    previous=gpu.getFrameCount();
    ramsyscall_printf("ENG_CAMPAIGN opening bytes=%u difficulty=%d\n",sceneRead,menu::flow.difficulty);
}
void streamPlay(){
    namespace audio=marcus::stepsAudio;
    const int tick=marcus::movie::cursor;
    if(menu::flow.playReady || tick<handoffTick-206)return;
    if(!requesting){
        if(!cd.Open(playSector,layout.play)){fail("PLAY_OPEN");return;}
        requesting=true;
        ramsyscall_printf("ENG_CAMPAIGN play_start tick=%d bytes=%u lba=%u size=%u\n",
                          tick,playRead,playSector,layout.play);
    }
    cd.Pump();
    if(cd.Failed()){fail("PLAY_CD");return;}
    if(!closingPlay){
        const unsigned free=prefix+audio::staging.capacity;
        if(playRead>free){fail("PLAY_OVERLAP");return;}
        read(arena,playRead,free<layout.play?free:layout.play);
        if(playRead==layout.play){
            closingPlay=true;
            cd.Close();
        }
    }
    if(closingPlay && cd.Closed()){
        marcus::gameplay={arena,layout.play};
        marcus::gameOffset=0;
        check(menu::flow.GameplayReady());
        ramsyscall_printf("ENG_CAMPAIGN play_ready tick=%d bytes=%u transferred=%u safe=%u wait=%u\n",
                          tick,playRead,cd.Transferred(),prefix+audio::staging.capacity,waitFields);
    }
}
void streamHall(){
    namespace path=marcus::walk::path;
    if(hallReady || path::route!=path::Combat)return;
    if(!readingHall){
        if(!cd.Open(hallSector,layout.hall)){fail("HALL_OPEN");return;}
        readingHall=true;
        ramsyscall_printf("ENG_CAMPAIGN hall_start tick=%u bytes=%u lba=%u size=%u\n",
                          replayTick,hallRead,hallSector,layout.hall);
    }
    cd.Pump();
    if(cd.Failed()){fail("HALL_CD");return;}
    if(!closingHall){
        // walk::load already completed the four synchronous texture DMAs.
        read(arena+sizeof(marcus::walk::Header),hallRead,layout.hall);
        if(hallRead==layout.hall){closingHall=true;cd.Close();}
    }
    if(closingHall && cd.Closed()){
        hallReady=true;
        ramsyscall_printf("ENG_CAMPAIGN hall_ready tick=%u bytes=%u transferred=%u\n",
                          replayTick,hallRead,cd.Transferred());
    }
}
bool canTick(){
    namespace path=marcus::walk::path;
    if(marcus::playingNow && path::route==path::Combat && path::done && !hallReady)return false;
    if(marcus::playingNow || menu::flow.CanAdvance(marcus::movie::cursor+1,handoffTick))return true;
    ++waitFields;
    marcus::stepsAudio::fill();
    marcus::stepsAudio::reclaimRam();
    return false;
}

// Keep the dashboard and the harness on the same RAM accounting. The linker
// reserves the whole pool, but free regions can be reused by the next phase.
void memory(){
    namespace audio=marcus::stepsAudio;
    unsigned live=0,openingLive=0,playLive=0;
    const char* part="menu";
    unsigned stage=0;
    if(inGame()){
        playLive=playRead;
        if(!marcus::playingNow){
            stage=2;
            part="opening";
            const auto& pool=marcus::movie::pool;
            openingLive=movieBytes-pool.capacity+pool.used;
        }else{
            stage=3;
            part="gameplay";
            // Only patch descriptors and skinned data survive the synchronous DMA.
            playLive-=playerUpload+roomUpload+domUpload;
            playLive+=hallRead;
            if(marcus::walk::yard::room::mode==8)
                playLive-=hallBytes+marcus::walk::dom::bytes-domUpload;
        }
        const unsigned sound=audio::bank.stream-audio::queued+audio::bank.choice-audio::loaded;
        live=openingLive+playLive+sound;
    }else{
        if(sceneRead || phase==Scene){
            stage=1;
            part="loading";
            openingLive=sceneRead;
        }
        const unsigned music=menu::music::data==tail?prefix:layout.music;
        live=sceneRead+(menuReady?music:frontRead);
    }
    check(live<=sizeof(arena));
    metrics::reusableBytes=sizeof(arena)-live;
    static unsigned last=~0u,peak=0;
    unsigned sp;
    asm volatile("move %0, $sp" : "=r"(sp));
    unsigned heap=reinterpret_cast<unsigned>(psyqo_heap_end());
    if(!heap)heap=reinterpret_cast<unsigned>(&__heap_start);
    const unsigned ram=heap-0x80010000u-metrics::reusableBytes+(reinterpret_cast<unsigned>(&__ram_top)-sp);
    if(stage!=last || ram>peak){
        if(last!=stage || ram-peak>=128*1024 || (sceneRead==layout.steps && stage==1)){
            ramsyscall_printf("ENG_RESIDENCY phase=%s tick=%u ram=%u live=%u opening=%u gameplay=%u\n",
                              part,replayTick,ram,live,openingLive,playLive);
            peak=ram;
            last=stage;
        }
    }
}
void pump(psyqo::GPU& gpu){
    if(phase==Opening || phase==Failed)return;
    if(phase==Logos || phase==Drain){showLogo(gpu);return;}
    if(phase==Locate){
        if(iso.BeginFind(&layout,"ASSETS.BIN;1"))phase=Directory;
        return;
    }
    if(phase==Directory){
        bool error=false;
        if(!iso.PollFind(&layout,range,error))return;
        iso.Consume(&layout);
        if(error || range.ByteLength<=sector || !cd.Open(range.FirstSector,sector)){fail("ISO");return;}
        ramsyscall_printf("ENG_CAMPAIGN assets lba=%u bytes=%u\n",range.FirstSector,range.ByteLength);
        phase=Header;
    }
    cd.Pump();
    if(cd.Failed()){fail("CD");return;}
    if(phase==Header){
        if(!cd.Read(&layout,sizeof(layout)))return;
        if(layout.magic!=0x344d4143 || layout.music<prefix ||
           layout.front>sizeof(arena) || layout.music>layout.front ||
           layout.front-layout.music!=630784+134368 || layout.steps!=openingBytes ||
           layout.play!=playBytes || layout.hall!=hallBytes || (layout.music&15) ||
           range.ByteLength!=sector+((layout.front+sector-1)&~(sector-1))+layout.steps+
                             ((layout.play+sector-1)&~(sector-1))+layout.hall){fail("SIZE");return;}
        sceneSector=range.FirstSector+1+(layout.front+sector-1)/sector;
        playSector=sceneSector+layout.steps/sector;
        hallSector=playSector+(layout.play+sector-1)/sector;
        cd.Close();
        phase=CloseHeader;
    }
    if(phase==CloseHeader && cd.Closed()){
        if(!cd.Open(range.FirstSector+1,layout.front)){fail("FRONT");return;}
        phase=Front;
    }
    if(phase==Front){
        auto* front=arena+sizeof(arena)-layout.front;
        read(front,frontRead,layout.front);
        const unsigned graphics=layout.front-layout.music;
        if(frontRead>=graphics+65536){
            if(!menuReady){
                menu::load(gpu,{front,layout.front},0);
                menuReady=true;
                previous=gpu.getFrameCount();
            }
            menu::music::available=frontRead-graphics;
        }
        if(frontRead<layout.front)return;
        cd.Close();
        phase=CloseFront;
    }
    if(phase==CloseFront && cd.Closed()){
        ramsyscall_printf("ENG_CAMPAIGN menu_end lba=%u transferred=%u scene=%u\n",
                          range.FirstSector+1,cd.Transferred(),sceneRead);
        phase=WaitChoice;
    }
    if(phase==WaitChoice && menu::flow.stage==menu::Flow::Loading){
        ramsyscall_printf("ENG_CAMPAIGN read_start difficulty=%d bytes=%u lba=%u size=%u\n",
                          menu::flow.difficulty,sceneRead,sceneSector,layout.steps);
        if(sceneRead || !cd.Open(sceneSector,layout.steps)){fail("SCENE");return;}
        phase=Scene;
    }
    if(phase==Scene){
        const unsigned safe=openingBytes-layout.music;
        if(menu::music::data!=tail && sceneRead>=safe)preserveMusic();
        read(openingBase,sceneRead,menu::music::data==tail?layout.steps:safe);
        menu::readWidth=sceneRead*132/layout.steps;
        if(sceneRead==layout.steps){
            ramsyscall_printf("ENG_CAMPAIGN read_end bytes=%u transferred=%u\n",sceneRead,cd.Transferred());
            cd.Close();
            phase=Closing;
        }
    }
    if(phase==Closing && cd.Closed()){
        menu::music::report("handoff");
        menu::music::stream.Close();
        psyqo::SPU::silenceChannels(0x3f0000);
        phase=Audio;
        return;
    }
    if(phase==Audio){
        // The closing stream may still have a nonzero voice envelope.
        // Acquire the same Helengine voice before replacing the menu bank.
        if(marcus::stepsAudio::bed.Open()){
            ramsyscall_printf("ENG_CAMPAIGN audio_wait=%u\n",audioWait);
            enter(gpu);
        }else if(++audioWait>=60)fail("SPU");
    }
}
bool frame(psyqo::GPU& gpu){
    if(inGame()){
        if(marcus::playingNow)streamHall();
        else streamPlay();
        if(inGame())return false;
    }
    const bool logo=phase==Logos || phase==Drain;
    pump(gpu);
    if(logo)return true;
    if(menuReady && phase!=Failed)return false;
    ctx=&buffers[gpu.getParity()&1];
    check(ctx->Begin(++seq));
    used=0;
    center(115,phase==Failed?"CD READ ERROR":"LOADING",ivory);
    check(ctx->Submit(gpu,{{.r=0,.g=0,.b=0}}));
    return true;
}
#endif
}
