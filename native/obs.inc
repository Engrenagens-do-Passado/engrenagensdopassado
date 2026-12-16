// Replay the calibrated 30 Hz track only. No video or host-rendered frames.
namespace obs {
constexpr int ticks=3602, first=2235, last=3504;
struct Input { Axes sticks; uint8_t keys, spare[3]; };
static_assert(sizeof(Input)==8);
const Input* track;
int frame=-1;
void load(const uint8_t* data,unsigned bytes){
    check(bytes==ticks*sizeof(Input));
    track=reinterpret_cast<const Input*>(data);
    ramsyscall_printf("ENG_OBS ready=1 inputs=%d\n",ticks);
}
void tick(int edge){
    if(edge&Siege::Square)info=!info;
    if(edge&Siege::Triangle){
        frame=-8;
        padHash=2166136261u;
        motion.Begin();
        motion.Z=motion.CameraZ=-325*64;
        yard::zooming=false;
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
    const bool active=frame>=first && frame<last;
    motion.Tick(a.lx,a.ly,a.rx,a.ry,active && (input.keys&1),active && (input.keys&8));
    yard::zooming=(input.keys&32)!=0 && frame>=first && frame<last;
    if(frame%300==0 || frame==first || frame==last)
        ramsyscall_printf("ENG_OBS tick=%d yaw=%d pitch=%d x=%d z=%d\n",frame,motion.Yaw,motion.Pitch,motion.X,motion.Z);
    ++frame;
}
}
