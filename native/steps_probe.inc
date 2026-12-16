// Include once in a harness target after Siege.cs and Walk.cs.
// The game owns the simulation. Every runner reads exactly the same bytes,
// and hashes integer fields rather than the host's endian-dependent memory.
#include "campaign_actions.inc"
namespace stepsProbe {
using Engrenagens::Siege;
Engrenagens::Walk motion{};
int ab(int x){return Siege::Abs(x);}
int clamp(int x,int l,int r){return Siege::Clamp(x,l,r);}
int blend(int a,int b,int w){return a+(((b-a)*w+128)>>8);}
struct Axes { int8_t lx,ly,rx,ry; };
struct Point { int x,y,z; };
#define ENG_STEPS
#define ENG_OBS
namespace path {
#define pathLog(...) ((void)0)
#include "path_motion.inc"
#undef pathLog
}
namespace obs {
#include "obs_motion.inc"
}
namespace yard {
int lens=206;
#include "steps_camera.inc"
}
#undef ENG_OBS
#undef ENG_STEPS

constexpr int ticks=840;
unsigned controls=2166136261u, states=2166136261u;
int cameraYaw=0;

void begin(const path::InterestTrack* flyby=nullptr){
    path::flyby=flyby;
    path::dialogueStart=flyby?220:202;
    motion.Begin();
    motion.Passage=motion.RecordedPassage=true;
    motion.Z=motion.CameraZ=-352*64;
    path::timeline.Reset();
    path::seen=0;
    controls=states=2166136261u;
}

#include "steps_hash.inc"
void advance(const obs::Input& input,bool recorded=true){
    const auto* bytes=reinterpret_cast<const uint8_t*>(&input);
    for(unsigned i=0;i<sizeof(input);i++) controls=(controls^bytes[i])*16777619u;
    obs::advance(input,true,recorded);
    if(path::done && path::route==path::Combat)motion.Block=true;
    hashStep(states,cameraYaw);
}
} // namespace stepsProbe
