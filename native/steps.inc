// One PS1 session. Only the opening owns the GPU pages until its last frame.
// The supplied PC recording returns control after 3286 frames at 60 Hz.
constexpr int handoffTick=1643;
namespace cinematic {
#include "intro.inc"
}
namespace playing {
#include "marcus.inc"
}
namespace marcus {
namespace movie=cinematic::marcus;
namespace walk=playing::marcus;
#include "steps_audio.inc"
Ps1EmbeddedAsset gameplay;
unsigned gameOffset;
bool playingNow=false,info=true,pulse=false;

void load(psyqo::GPU& gpu,const Ps1EmbeddedAsset& block,unsigned offset){
    constexpr unsigned sceneBytes=3*1024*1024;
    check(block.Length>offset+sceneBytes+stepsAudio::bytes);
    gameplay={block.Data,block.Length-sceneBytes-stepsAudio::bytes};
    gameOffset=offset;
    const auto* sound=block.Data+gameplay.Length;
    movie::load(gpu,block,block.Length-sceneBytes);
    stepsAudio::load(sound);
    metrics::spuBytes=stepsAudio::spuLive;
}

void tick(int buttons,const Sample& s){
    if(!playingNow){
        movie::tick(buttons,s);
        info=movie::info;
        pulse=movie::pulse;
        if(movie::cursor==0)ramsyscall_printf("ENG_STEPS start\n");
        if(movie::cursor>=0)replayTick=movie::cursor+1;
        if(movie::cursor<handoffTick){
            stepsAudio::movieTick(movie::cursor);
            metrics::spuBytes=stepsAudio::spuLive;
            return;
        }

        // The last cinematic ordering table has drained and CIN2 is free.
        check(!movie::pool.used && !movie::count);
        walk::load(*movie::device,gameplay,gameOffset);
        walk::info=info;
        if(walk::yard::room::mode==6){
            walk::motion.RecordedPassage=true;
            walk::padHash=2166136261u;
            walk::obs::frame=0;
        }
        playingNow=true;
        ramsyscall_printf("ENG_STEPS handoff tick=%d available=%u dropped=%u\n",
                          handoffTick,metrics::reusableBytes,movie::dropped);
        stepsAudio::handoff();
    }
    const int oldPhase=walk::motion.Phase;
    walk::tick(buttons&~Siege::Triangle,s);
    stepsAudio::gameTick(oldPhase);
    metrics::spuBytes=stepsAudio::spuLive;
    if(walk::obs::frame>=0)
        replayTick=handoffTick+clamp(walk::obs::frame,0,walk::obs::ticks);
    info=walk::info;
    pulse=walk::pulse;
}

namespace yard::room {
void begin(psyqo::GPU& gpu){
    if(playingNow)walk::yard::room::begin(gpu);
    else movie::yard::room::begin(gpu);
}
void submit(psyqo::GPU& gpu){
    if(playingNow)walk::yard::room::submit(gpu);
    else movie::yard::room::submit(gpu);
}
}
void render(){
    if(playingNow){
        walk::render();
        stepsAudio::gameFrame();
    }else{
        // At low frame rates a predicted double-buffer flip can precede
        // the corresponding audio by most of a field pair. Keep the
        // subtitle and the voice tied to the same submitted buffer.
        int target=stepsAudio::captionTick();
        if(rate10>0 && rate10<180 && target>0)--target;
        movie::render(target);
        stepsAudio::submitted();
    }
#ifdef ENG_DEV32
    // The runner reads this word on the guest CPU bus after each field.
    if(!walk::yard::room::touring()){
        unsigned visible=replayTick;
        if(playingNow && walk::obs::frame>walk::obs::ticks)++visible;
        *reinterpret_cast<volatile uint32_t*>(0x81fffffcu)=visible;
    }
#endif
}
}
