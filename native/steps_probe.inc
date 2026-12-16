// Include once in a harness target after Siege.cs and Walk.cs.
// The game owns the simulation. Every runner reads exactly the same bytes,
// and hashes integer fields rather than the host's endian-dependent memory.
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
    path::route=path::None;
    path::age=path::response=-1;
    path::elapsed=path::lastButtons=0;
    path::waiting=path::done=false;
    path::seen=0;
    controls=states=2166136261u;
}

void advance(const obs::Input& input){
    const auto* bytes=reinterpret_cast<const uint8_t*>(&input);
    for(unsigned i=0;i<sizeof(input);i++) controls=(controls^bytes[i])*16777619u;
    obs::advance(input,true);
    if(path::done && path::route==path::Combat)motion.Block=true;
    int yaw=motion.Yaw, s=motion.ViewSin, c=motion.ViewCos;
    cameraYaw=path::viewYaw();
    motion.Yaw=cameraYaw;
    motion.ViewSin=motion.Wave(cameraYaw);
    motion.ViewCos=motion.Wave(cameraYaw+16384);
    yard::setup(true);
    motion.Yaw=yaw;
    motion.ViewSin=s;
    motion.ViewCos=c;
    const int fields[]={motion.X,motion.Z,yaw,motion.Pitch,motion.Facing,motion.Phase,
        motion.Weight,motion.AimWeight,motion.RoadieWeight,path::age,int(path::route),
        path::response,int(path::waiting),int(motion.Block),cameraYaw,
        yard::focusX,yard::focusZ,yard::pivot,yard::distance,yard::shoulder,
        yard::tiltSin,yard::tiltCos,yard::centre};
    for(int v:fields)states=(states^static_cast<uint32_t>(v))*16777619u;
}
} // namespace stepsProbe
