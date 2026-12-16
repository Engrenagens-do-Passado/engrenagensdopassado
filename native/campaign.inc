// One disc session, one GPU and one SPU. Only the active phase owns the CD.
namespace campaign {
namespace menu=development::menu;
using Status=Ps1HvidPlayer::Status;
enum Phase { Logos, Drain, Locate, Directory, Header, Front, Prefetch, Closing, Audio, Opening, Failed };
Phase phase=Logos;
psyqo::CDRomDevice drive;
Ps1SdkDiscSectorReader iso{drive};
Ps1DiscStream cd{drive};
Ps1HvidPlayer* player;
constexpr const char* films[]={"EPIC.HVD","MGS.HVD"};
unsigned film=0;
struct Layout { unsigned magic,front,music,steps; } layout{};
Ps1DiscFileRange range{};
alignas(16) uint8_t arena[6*1024*1024];
alignas(16) uint8_t tail[128*1024];
unsigned frontRead=0,sceneRead=0,audioWait=0;
bool menuReady=false;

bool inGame(){return phase==Opening;}
void fail(const char* reason){
    ramsyscall_printf("ENG_CAMPAIGN error=%s phase=%u\n",reason,unsigned(phase));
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
    if(phase==Drain){
        if(!player->Idle())return;
        if(++film==2){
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
    player->Close();
    phase=Drain;
}
void read(uint8_t* dst,unsigned& offset,unsigned limit){
    unsigned bytes=cd.Available();
    if(bytes>16384)bytes=16384;
    if(bytes>limit-offset)bytes=limit-offset;
    if(bytes && cd.Read(dst+offset,bytes))offset+=bytes;
}

// The front end is resident at the high end of the scene pool. The GPU
// and SPU own the images and effects once loaded. Only the song is live.
void preserveMusic(){
    namespace music=menu::music;
    const unsigned left=music::length-music::cursor;
    const unsigned first=left<sizeof(tail)?left:sizeof(tail);
    __builtin_memcpy(tail,music::data+music::cursor,first);
    if(first<sizeof(tail))__builtin_memcpy(tail+first,music::data,sizeof(tail)-first);
    music::data=tail;
    music::cursor=0;
    music::available=music::length=sizeof(tail);
    ramsyscall_printf("ENG_CAMPAIGN loading difficulty=%d prefetched=%u\n",menu::difficulty,sceneRead);
}
void enter(psyqo::GPU& gpu){
    gpu.waitChainIdle();
    metrics::sceneVram=0;
    metrics::spuBytes=0xc000;
    menu::open(menu::Playing);
    marcus::load(gpu,{arena,layout.steps},0);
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
    ramsyscall_printf("ENG_CAMPAIGN opening bytes=%u difficulty=%d\n",sceneRead,menu::difficulty);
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
        if(error || !cd.Open(range.FirstSector,range.ByteLength)){fail("ISO");return;}
        ramsyscall_printf("ENG_CAMPAIGN assets lba=%u bytes=%u\n",range.FirstSector,range.ByteLength);
        phase=Header;
    }
    cd.Pump();
    if(cd.Failed()){fail("CD");return;}
    if(phase==Header){
        if(!cd.Read(&layout,sizeof(layout)))return;
        if(layout.magic!=0x314d4143 || layout.music<sizeof(tail) ||
           layout.front>sizeof(arena) || layout.music>layout.front ||
           layout.front-layout.music!=630784+134368 || layout.steps>sizeof(arena) ||
           layout.steps<4*1024*1024 || ((layout.music|layout.steps)&15) ||
           range.ByteLength!=sizeof(layout)+layout.front+layout.steps){fail("SIZE");return;}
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
                metrics::startUs=metrics::now();
            }
            menu::music::available=frontRead-graphics;
        }
        if(frontRead<layout.front)return;
        phase=Prefetch;
    }
    if(phase==Prefetch){
        const unsigned safe=sizeof(arena)-layout.music;
        if(menu::loadCommitted && menu::music::data!=tail && sceneRead>=safe)preserveMusic();
        read(arena,sceneRead,menu::music::data==tail?layout.steps:safe);
        if(menu::loadCommitted && sceneRead==layout.steps){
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
    if(inGame())return false;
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
}
