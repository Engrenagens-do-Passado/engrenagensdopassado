// Reference runner for the exact PS1 Steps track. No frame or asset is baked.
#include <cstring>
#include <cstdio>
#include <cstdint>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

#define public
#define sealed
#define class struct
#define const static constexpr
#include "../codebase/Siege.cs"
#include "../codebase/Walk.cs"
#undef const
#undef class
#undef sealed
#undef public

#include "../native/steps_probe.inc"

int main(int argc,char** argv) {
    using namespace stepsProbe;
    const bool trace=argc==2 && !std::strcmp(argv[1],"--trace");
    const bool interest=argc==2 && !std::strcmp(argv[1],"--interest");
    if(argc>1 && !trace && !interest)return 3;
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);
#endif
    path::InterestTrack channel{};
    if(interest && (std::fread(&channel,sizeof(channel),1,stdin)!=1 || !channel.valid()))return 4;
    begin(interest?&channel:nullptr);
    for(int tick=0;tick<(interest?2064:ticks);tick++){
        obs::Input input{};
        if(std::fread(&input,sizeof(input),1,stdin)!=1)return 1;
        advance(input);
        if(interest){
            std::printf("%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %u %u %u %d %d %d %u %u\n",
                tick,input.keys,motion.X,motion.Z,motion.Yaw,motion.Pitch,cameraYaw,
                yard::tiltSin,yard::tiltCos,yard::lens,motion.HallTicks,path::eventFrame,
                int(motion.EventActive),motion.TargetX,motion.TargetY,motion.TargetZ,
                motion.LookTicks,int(motion.LookDoor),int(motion.Objectives),int(motion.DoorTask),
                int(motion.NearDoor),motion.DoorTicks,controls,states,path::impactMask,
                yard::rollSin,yard::shoulder,yard::pivot,path::motorSmall,path::motorLarge);
            continue;
        }
        if(trace){
            // setup() uses the directed camera. advance() has already restored
            // the player's yaw, which can differ while looking into the cell.
            std::printf("%d %d %d %d %d %d %d %d %d %d %d %u %u %d %d %d %d %d %d %d %d\n",
                tick,motion.X,motion.Z,motion.Yaw,motion.Pitch,cameraYaw,
                path::age,int(path::waiting),int(path::route),path::response,
                int(motion.Block),controls,states,yard::focusX,yard::focusZ,
                yard::pivot,yard::distance,motion.Wave(cameraYaw),motion.Wave(cameraYaw+16384),
                yard::tiltSin,yard::tiltCos);
            continue;
        }
        int prompt=path::waiting?1:path::response>=0 && path::response<36?2:0;
        std::printf("%d %d %d %d %d %d %d %d %d %d %d %d\n",
            motion.X/64,motion.Z/64,cameraYaw&65535,motion.Pitch,motion.Facing&65535,
            motion.Phase,motion.Weight,motion.AimWeight,motion.RoadieWeight,
            path::response,prompt,path::age);
    }
    return motion.Block && path::route==path::Combat && std::getchar()==EOF ? 0 : 2;
}
