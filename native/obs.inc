// Replay the calibrated 30 Hz track only. No video or host-rendered frames.
namespace obs {
constexpr int capacity=3602, first=2235, last=3504;
int ticks=capacity;
#include "obs_motion.inc"
const Input* track;
int frame=-1;
void load(const uint8_t* data,unsigned bytes){
    check(bytes==capacity*sizeof(Input));
#if defined(ENG_STEPS)
    const auto *header=reinterpret_cast<const uint32_t*>(data);
    if(header[0]==0x31524f44u){ // DOR1 stores just the five meaningful input bytes.
        check(header[1]==2064);
        ticks=header[1];
        path::dialogueStart=220;
    }else{
        ticks=840;
        path::dialogueStart=202;
    }
#else
    ticks=yard::room::mode==6?900:capacity;
#endif
    track=reinterpret_cast<const Input*>(data);
    ramsyscall_printf("ENG_OBS ready=1 inputs=%d\n",ticks);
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
    Input input{};
#if defined(ENG_STEPS)
    if(ticks>840){
        const auto *sample=reinterpret_cast<const uint8_t*>(track)+8+frame*5;
        __builtin_memcpy(&input,sample,5);
    }else
#endif
    input=track[frame];
    const auto* raw=reinterpret_cast<const uint8_t*>(&input);
    for(unsigned i=0;i<sizeof(Input);++i)padHash=(padHash^raw[i])*16777619u;
    advance(input,motion.RecordedPassage || (frame>=first && frame<last));
#if defined(ENG_STEPS)
    if(ticks>840 && (motion.LookTicks==12 || motion.Objectives || motion.DoorTicks==1)){
        if(motion.DoorTicks==1 || frame%30==0)
            ramsyscall_printf("ENG_DOOR tick=%d look=%d objectives=%d task=%d open=%d x=%d z=%d\n",
                frame,motion.LookTicks,int(motion.Objectives),int(motion.DoorTask),
                motion.DoorTicks,motion.X/64,motion.Z/64);
    }
#endif
    effectsTick();
    if(frame%300==0 || frame==first || frame==last || (motion.RecordedPassage && frame%30==0))
        ramsyscall_printf("ENG_OBS tick=%d yaw=%d pitch=%d x=%d z=%d\n",frame,motion.Yaw,motion.Pitch,motion.X,motion.Z);
    replayTick=++frame;
}
}
