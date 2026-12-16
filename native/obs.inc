// Replay the calibrated 30 Hz track only. No video or host-rendered frames.
namespace obs {
constexpr int capacity=3602, first=2235, last=3504;
int ticks=capacity;
struct Input { Axes sticks; uint8_t keys, spare[3]; };
static_assert(sizeof(Input)==8);
const Input* track;
int frame=-1;
void load(const uint8_t* data,unsigned bytes){
    check(bytes==capacity*sizeof(Input));
#if defined(ENG_STEPS)
    ticks=840;
#else
    ticks=yard::room::mode==6?900:capacity;
#endif
    track=reinterpret_cast<const Input*>(data);
    ramsyscall_printf("ENG_OBS ready=1 inputs=%d\n",ticks);
}
void bounds(){
    // Collision envelope for the centre cell, its door and the main hall.
    motion.X=clamp(motion.X,-402*64,(motion.Passage?844:405)*64);
    motion.Z=clamp(motion.Z,-539*64,318*64);
    // Keep the actor in front of the four columns and the bent door.
    // Leave a channel through the gate in the centre of the row.
    if(motion.Z < -84*64 && ab(motion.X)>61*64){
        if(motion.CameraZ < -114*64)
            motion.X=clamp(motion.X,-65*64,65*64);
        else motion.Z=-84*64;
    }
}
void tick(int edge){
    if(edge&Siege::Square)info=!info;
    if(edge&Siege::Triangle){
        frame=-8;
        padHash=2166136261u;
        motion.Begin();
        motion.Passage=motion.RecordedPassage=yard::room::mode==6;
        motion.Z=motion.CameraZ=-352*64;
        pulse=true;
    }
    if(frame==-1 && !pulse)return;
    if(frame<0){++frame;return;}
    if(frame>=ticks){
        pulse=frame<ticks+8;
        if(frame==ticks)
            ramsyscall_printf("ENG_OBS end hud=%d ticks=%d hash=%u dropped=%u\n",int(info),frame,padHash,dropped);
        if(pulse)++frame;
        return;
    }
    pulse=false;
    const Input& input=track[frame];
    const auto* raw=reinterpret_cast<const uint8_t*>(&input);
    for(unsigned i=0;i<sizeof(Input);++i)padHash=(padHash^raw[i])*16777619u;
    const auto a=input.sticks;
    const bool active=motion.RecordedPassage || (frame>=first && frame<last);
#if defined(ENG_STEPS)
    // The left PC choice is LT on Xbox and L2 on DualShock.
    int choice=((input.keys&16)?Siege::L2:0)|((input.keys&32)?Siege::R2:0);
    if(path::tick(choice,true))motion.Tick(0,0,0,0);
    else
#endif
    motion.Tick(a.lx,a.ly,a.rx,a.ry,active && (input.keys&1),active && (input.keys&8),
                active && (input.keys&32),active && (input.keys&16));
    bounds();
    effectsTick();
    if(frame%300==0 || frame==first || frame==last || (motion.RecordedPassage && frame%30==0))
        ramsyscall_printf("ENG_OBS tick=%d yaw=%d pitch=%d x=%d z=%d\n",frame,motion.Yaw,motion.Pitch,motion.X,motion.Z);
    replayTick=++frame;
}
}
