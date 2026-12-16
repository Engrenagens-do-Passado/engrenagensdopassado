// PS1 character viewer. The host supplies a bind mesh and bone transforms,
// never posed vertices or rendered frames. All skinning runs on the R3000A.
namespace marcus {
struct Header {
    uint32_t magic;
    uint16_t vertices, faces, joints, clips, poses, lengths[7], lancer;
    uint8_t upperBegin, upperEnd;
    bool walking()const{return upperEnd!=0;}
    bool wretch()const{return clips==5 && !walking() && !lancer;}
};
struct Vec { int16_t x,y,z; };  // 1/64 of a mesh unit.
struct Skin { Vec a,b; uint8_t first,second,mix; int8_t nx,ny,nz; uint8_t pad[2]; };
struct Face { uint16_t a,b,c; uint8_t u0,v0,u1,v1,u2,v2,page,pad; };
struct Pose { int16_t r[9]; Vec t; };
static_assert(sizeof(Header)==32 && sizeof(Skin)==20 && sizeof(Face)==14 && sizeof(Pose)==24);
const Header* header;
const Skin* vertices;
const Face* faces;
const Pose* animation;
struct Projected { int x,y,z; psyqo::Color color; };
Projected viewPoints[600];
const char* const names[]={"IDLE","WALK","RUN","ROADIE RUN","KICK","GET UP","HEADSET"};
const char* const creatureNames[]={"RUN A","SWIPE","PRISON A","PRISON B","CLIMB TURN"};
int clip=0, step=0, angle=36, zoom=0, elevation=0, previousButtons=0;
bool spin=false, paused=false, info=true;
unsigned drawn=0, maximum=0, dropped=0;
Engrenagens::Walk motion{};
constexpr int duration=621;
struct Axes { int8_t lx,ly,rx,ry; };
const Axes* replay=nullptr;
int route=0, cursor=-1;
unsigned padHash=0;
bool pulse=false;
// Eight ticks of cyan mark either side of a take in the raw capture.
// Retime and trim at these emulated frames, regardless of host speed.
struct Take {
    int time=-1;
    bool advance(int edge,int length){
        if(edge&Siege::Square)info=!info;
        if(edge&Siege::Triangle)time=0;
        else if(time<0 || time>=length+16)return false;
        else ++time;
        pulse=time<8 || (time>=length+8 && time<length+16);
        return time==length+8;
    }
} take;
int blend(int a,int b,int w){return a+(((b-a)*w+128)>>8);}
#if defined(ENG_STEPS)
#include "path.inc"
#endif
#include "courtyard.inc"
void effectsTick();
#if defined(ENG_OBS) && !defined(ENG_HALL)
#include "obs.inc"
int component(const int16_t* axis,Vec v,int base);
Vec pose(const Pose& m,Vec v);
void mixPose(Pose& out,const Pose& a,const Pose& b,int w);
#include "dom.inc"
#endif
#if defined(ENG_OBS)
void tickTour(int edge){
    using namespace yard::room;
    bool ended;
    if(markTour){
        ended=take.advance(edge,600);
        tour=clamp(take.time-8,0,600);
    }else{
        if(edge&Siege::Square)info=!info;
        if(edge&Siege::Triangle)tour=0;
        ended=tour>=0 && tour<600 && ++tour==600;
    }
    if(ended)
        ramsyscall_printf("ENG_TOUR end hud=%d peak=%u dropped=%u\n",int(info),yard::peak,dropped);
#ifdef ENG_HALL_VERIFY
    // Report the displayed buffer after the two deferred GPU flips.
    if(mode==7)*reinterpret_cast<volatile uint32_t*>(0x81fffffcu)=seq>1?seq-1:0;
#elif defined(ENG_DEV32)
    if(mode==7)*reinterpret_cast<volatile uint32_t*>(0x81fffffcu)=unsigned(tour)+1;
#endif
}
void renderTour(){
    yard::triangles=0;
    yard::room::camera();
    yard::room::render();
#if !defined(ENG_HALL)
    if(yard::room::mode==3)dom::draw(clamp(yard::room::tour,0,600));
#endif
    if(pulse)rect(16,24,24,24,0x00ffff,1);
}
#endif
#if !defined(ENG_HALL)
#if defined(ENG_OBS)
void prisonStart(){
    motion.Begin();
    motion.Passage=yard::room::seam!=0;
    motion.Z=motion.CameraZ=-352*64;
    if(yard::room::mode==5){
        motion.X=motion.CameraX=576*64;
        motion.Z=motion.CameraZ=112*64;
        motion.Facing=motion.Yaw=16384;
        motion.ViewSin=1024;
        motion.ViewCos=0;
    }
    dom::clock=0;
}
#endif
void load(psyqo::GPU& gpu,const Ps1EmbeddedAsset& block,unsigned offset){
    header=reinterpret_cast<const Header*>(block.Data+offset);
    check(header->magic==0x3143524d && header->vertices<=600 && header->faces<=768 &&
          (header->clips==7 || header->wretch()) && header->joints>0 && header->joints<=108);
    constexpr int locomotionFrames[]={50,40,40,40,40,16,4*20+10+4*8};
    unsigned total=0;
    for(int i=0;i<header->clips;i++){
        int n=header->lengths[i];
        check(n>0 && (!header->walking() || n==locomotionFrames[i]));
        total+=header->wretch()?(n+1)/2:n;
    }
    check(total==header->poses && offset+sizeof(Header)+4*256*256*2+header->vertices*sizeof(Skin)
        +header->faces*sizeof(Face)+total*header->joints*sizeof(Pose)<=block.Length);
    metrics::sceneVram=4*256*256*2;
    const auto* tex=reinterpret_cast<const uint16_t*>(header+1);
    for(int j=0;j<4;++j){
        gpu.uploadToVRAM(tex,psyqo::Rect{int16_t(j&1?768:320),int16_t((j>>1)*256),256,256});
        tex+=256*256;
    }
    vertices=reinterpret_cast<const Skin*>(tex);
    faces=reinterpret_cast<const Face*>(vertices+header->vertices);
    animation=reinterpret_cast<const Pose*>(faces+header->faces);
    if(header->lancer)angle=916;
    if(header->walking()){
        check(header->upperBegin<header->upperEnd && header->upperEnd<=header->joints);
        const auto* end=reinterpret_cast<const uint8_t*>(animation+total*header->joints);
        const unsigned hudOffset=(unsigned(end-(block.Data+offset))+3u)&~3u;
        constexpr unsigned hudBytes=4+64*54*2;
        check(hudOffset+hudBytes<=1024*1024-4-2*duration*sizeof(Axes) &&
              offset+hudOffset+hudBytes<=block.Length);
        const auto* hud=block.Data+offset+hudOffset;
        check(hud[0]=='H' && hud[1]=='U' && hud[2]=='D' && hud[3]=='1');
        gpu.uploadToVRAM(reinterpret_cast<const uint16_t*>(hud+4),psyqo::Rect{576,64,64,54});
        metrics::sceneVram+=64*54*2;
        motion.Begin();
        angle=512;
#if defined(ENG_OBS)
        constexpr unsigned roomOffset=1024*1024;
        metrics::sceneVram+=(64*8+192*384)*2;
#if defined(ENG_STEPS)
        metrics::sceneVram+=64*64*2;
#endif
        constexpr unsigned domOffset=roomOffset+yard::room::bytes;
        constexpr unsigned trackOffset=domOffset+dom::bytes;
        check(block.Length>=offset+trackOffset);
        yard::room::load(gpu,block.Data+offset+roomOffset);
        dom::load(gpu,block.Data+offset+domOffset);
        obs::load(block.Data+offset+trackOffset,block.Length-offset-trackOffset);
        prisonStart();
#else
        const uint8_t* tail=block.Data+block.Length-4-2*duration*sizeof(Axes);
        if(tail[0]=='P' && tail[1]=='A' && tail[2]=='D' && tail[3]=='1'){
            check(reinterpret_cast<const uint8_t*>(animation+total*header->joints)<=tail);
            replay=reinterpret_cast<const Axes*>(tail+4);
            ramsyscall_printf("ENG_MATCH ready=1\n");
        }
#endif
        ramsyscall_printf("ENG_WALK ready=1\n");
    }
    for(int i=0;i<header->vertices;++i)
        check(vertices[i].first<header->joints && vertices[i].second<header->joints);
    for(int i=0;i<header->faces;++i){
        const auto& f=faces[i];
        check(f.a<header->vertices && f.b<header->vertices && f.c<header->vertices && f.page<4);
    }
    // One small radial studio backdrop, behind all polygon buckets.
    static uint16_t shadeMap[64*64];
    for(int y=0;y<64;++y)for(int x=0;x<64;++x){
        int a=x-32,b=y-32;
        int v=clamp(6-(a*a+b*b)/180,1,6);
        if(y>51)v+=clamp((64-y)/5,0,2);
        if(a*a+22*(y-57)*(y-57)<112)v=1;
        shadeMap[y*64+x]=v+((v+1)<<5)+((v+2)<<10);
    }
    gpu.uploadToVRAM(shadeMap,psyqo::Rect{576,0,64,64});
#if defined(ENG_STEPS)
    path::load(gpu,reinterpret_cast<const uint8_t*>(obs::track));
#endif
    ramsyscall_printf("ENG_MARCUS ready=1 verts=%u triangles=%u joints=%u poses=%u\n",
        header->vertices,header->faces,header->joints,header->poses);
    if(header->wretch())ramsyscall_printf("ENG_WRETCH ready=1 clips=%u\n",header->clips);
}
void creatureTick(int edge){
    // Four running strides followed by the four one-shot sequences.
    int length=3*header->lengths[0];
    for(int i=0;i<header->clips;++i)length+=header->lengths[i];
    if(take.advance(edge,length))
        ramsyscall_printf("ENG_WRETCH end hud=%d ticks=%d peak=%u dropped=%u\n",int(info),length,maximum,dropped);
    int f=clamp(take.time-8,0,length-1);
    int run=header->lengths[0];
    if(f<4*run)f%=run;
    else f-=3*run;
    clip=0;
    while(f>=header->lengths[clip])f-=header->lengths[clip++];
    step=f;
    // Look up at the two prison clips from the cell side of the grate.
    constexpr int start[]={150,27,-115,-340,160}, end[]={20,27,-220,-200,230};
    constexpr int low[]={28,37,171,165,63}, high[]={45,37,222,114,100};
    int phase=(clip?step:clamp(take.time-8,0,4*run-1))*256/(clip?header->lengths[clip]:4*run);
    angle=blend(start[clip],end[clip],phase)&1023;
    elevation=blend(low[clip],high[clip],phase);
}
void tick(int buttons,const Sample& s){
    const int edge=buttons&~previousButtons;
    previousButtons=buttons;
    if(header->wretch()){creatureTick(edge);return;}
#if defined(ENG_OBS)
    if(yard::room::touring()){tickTour(edge);return;}
    if(!yard::room::mode || yard::room::mode==6){obs::tick(edge);return;}
    if(edge&Siege::L3)prisonStart();
#endif
    if(header->walking()){
        if(replay){
            if(edge&(Siege::Triangle|Siege::X)){
                route=(edge&Siege::X)?1:0;
                cursor=-7;
                padHash=2166136261u;
                motion.Begin();
                motion.X=motion.CameraX=(route?0:-340)*64;
                motion.Z=motion.CameraZ=(route?-455:-430)*64;
            }
            if(edge&Siege::Square)info=!info;
            if(cursor==-1 && !pulse)return;
            pulse=cursor<0 || (cursor>=duration && cursor<duration+7);
            if(cursor>=0 && cursor<duration){
                const Axes& a=replay[route*duration+cursor];
                motion.Tick(a.lx,a.ly,a.rx,a.ry);
                const auto* raw=reinterpret_cast<const uint8_t*>(&a);
                for(int i=0;i<4;i++)padHash=(padHash^raw[i])*16777619u;
                if(cursor==duration-1)ramsyscall_printf("ENG_MATCH route=%d hud=%d hash=%u yaw=%d pitch=%d dropped=%u\n",
                    route,int(info),padHash,motion.Yaw,motion.Pitch,dropped);
            }
            if(cursor<duration+7)++cursor;
            return;
        }
        if(edge&Siege::Start)paused=!paused;
        if(edge&Siege::Square)info=!info;
#if !defined(ENG_OBS)
        if(edge&Siege::L3)motion.Begin();
#endif
        if(!paused){
#if defined(ENG_STEPS)
            if(path::tick(buttons,false))motion.Tick(0,0,0,0);
            else
#endif
            motion.Tick(s.lx,s.ly,s.rx,s.ry,(buttons&Siege::X)!=0,
                        (buttons&Siege::L1)!=0,(buttons&Siege::L2)!=0,(buttons&Siege::R2)!=0);
#if defined(ENG_OBS)
            obs::bounds();
            dom::clock=(dom::clock+1)%50;
#endif
            effectsTick();
        }
        return;
    }
    if(edge&(Siege::X|Siege::Circle)){
        clip=(clip+((edge&Siege::X)?1:6))%7;
        step=0;
        ramsyscall_printf("ENG_MARCUS clip=%u\n",clip);
    }else if(!paused || (edge&Siege::R3))step=(step+1)%header->lengths[clip];
    if(edge&Siege::Start)paused=!paused;
    if(edge&Siege::Triangle)spin=!spin;
    if(edge&Siege::Square)info=!info;
    if(ab(s.rx)>20){angle+=s.rx/8;spin=false;}
    if(ab(s.ry)>20)elevation=clamp(elevation+s.ry/42,-28,84);
    if(spin)angle+=2;
    angle&=1023;
    zoom=clamp(zoom+((buttons&Siege::R1)?9:0)-((buttons&Siege::L1)?9:0),-110,440);
    if(edge&Siege::L3){zoom=elevation=0;angle=header->lancer?916:36;spin=false;}
}
int component(const int16_t* axis,Vec v,int base){
    return base+((axis[0]*v.x+axis[1]*v.y+axis[2]*v.z)>>12);
}
Vec pose(const Pose& m,Vec v){
    return {int16_t(component(m.r,v,m.t.x)),int16_t(component(m.r+3,v,m.t.y)),
            int16_t(component(m.r+6,v,m.t.z))};
}
int sine(int n){return blend(sn(n>>2),sn((n>>2)+1),(n&3)*64);}
// Linear crossfade in model space, once per joint before vertex skinning.
// A diagonal combines the two adjacent cycles at the same fractional frame.
Pose current[108];
void mixPose(Pose& out,const Pose& a,const Pose& b,int w){
    for(int i=0;i<9;i++)out.r[i]=int16_t(blend(a.r[i],b.r[i],w));
    out.t={int16_t(blend(a.t.x,b.t.x,w)),int16_t(blend(a.t.y,b.t.y,w)),int16_t(blend(a.t.z,b.t.z,w))};
}
const Pose* walkingPose(){
    const auto& m=motion;
    const int count=header->joints;
    const Pose* idle=animation+m.Idle*count;
    if(!m.Weight)return idle;
    int weights[]={m.Forward,m.Back,m.Left,m.Right};
    int sum=0;
    for(int i=0;i<4 && m.RoadieWeight<256;i++)if(weights[i]){
        sum+=weights[i];
        const int ratio=weights[i]*256/sum;
        const Pose* walk=animation+(50+i*40)*count;
        const Pose* jog=animation+(226+i*20)*count;
        const int phase=m.Phase/2;
        const Pose* a=walk+(m.Phase>>8)*count;
        const Pose* b=walk+((m.Phase>>8)+1)%40*count;
        const Pose* c=jog+(phase>>8)*count;
        const Pose* d=jog+((phase>>8)+1)%20*count;
        for(int j=0;j<count;j++){
            Pose p;
            if(m.JogWeight<256)mixPose(p,a[j],b[j],m.Phase&255);
            if(m.JogWeight>0){
                Pose running;
                mixPose(running,c[j],d[j],phase&255);
                if(m.JogWeight==256)p=running;
                else mixPose(p,p,running,m.JogWeight);
            }
            if(sum==weights[i])current[j]=p;
            else mixPose(current[j],current[j],p,ratio);
        }
    }
    if(m.RoadieWeight){
        // All cycles start with the same planted foot. Preserve that contact
        // during a transition instead of restarting the run on button down.
        const int phase=m.Phase*16/40;
        const Pose* cycle=animation+210*count;
        const Pose* a=cycle+(phase>>8)*count;
        const Pose* b=cycle+((phase>>8)+1)%16*count;
        for(int j=0;j<count;j++){
            Pose p;
            mixPose(p,a[j],b[j],phase&255);
            if(m.RoadieWeight==256)current[j]=p;
            else mixPose(current[j],current[j],p,m.RoadieWeight);
        }
    }
    if(m.Weight<256)for(int j=0;j<count;j++)mixPose(current[j],idle[j],current[j],m.Weight);
    return current;
}
const Pose* locomotionPose(){
    const auto& m=motion;
    if(!m.RaiseWeight)return walkingPose();
    const Pose* base=m.RaiseWeight<256?walkingPose():nullptr;
    const int count=header->joints;
    const Pose* aim=animation+306*count;
    const int lateral=m.Left+m.Right;
    const int ratio=m.Weight?lateral*256/m.Weight:0;
    const int forward=m.Back?1:0, side=m.Right?3:2;
    const int pitch=m.Pitch+165*m.Flash;
    const int sine=m.Wave(pitch), cosine=m.Wave(pitch+16384);
    // The two directional samples and the idle loop retain the phase of the
    // underlying locomotion even across rapid L2 presses.
    for(int j=0;j<count;j++){
        auto sample=[&](Pose& dst,int start,int frames,int phase){
            const Pose* cycle=aim+start*count+j;
            int frame=phase>>8;
            mixPose(dst,cycle[frame*count],cycle[((frame+1)%frames)*count],phase&255);
        };
        Pose p;
        if(m.Weight){
            sample(p,10+(ratio==256?side:forward)*8,8,m.Phase/5);
            if(ratio && ratio<256){
                Pose strafe;
                sample(strafe,10+side*8,8,m.Phase/5);
                mixPose(p,p,strafe,ratio);
            }
        }
        if(m.Weight<256){
            Pose idle;
            sample(idle,0,10,m.Idle*256/5);
            if(!m.Weight)p=idle;
            else mixPose(p,idle,p,m.Weight);
        }
        if(j>=header->upperBegin && j<header->upperEnd){
            // Pitch the chest, arms, hands and attached prop together before
            // skinning. Rotate the basis as well as the joint positions.
            for(int k=0;k<3;k++){
                int y=p.r[3+k],z=p.r[6+k];
                p.r[3+k]=int16_t((cosine*y-sine*z)>>10);
                p.r[6+k]=int16_t((sine*y+cosine*z)>>10);
            }
            int y=p.t.y-8*64,z=p.t.z-114*64;
            p.t.y=int16_t((8-m.Flash)*64+((cosine*y-sine*z)>>10));
            p.t.z=int16_t(114*64+((sine*y+cosine*z)>>10));
        }
        if(base)mixPose(current[j],base[j],p,m.RaiseWeight);
        else current[j]=p;
    }
    return current;
}
void hudSprite(int x,int y,int w,int h,int u,int v,int tw,int th,int layer,int color=0x808080){
    v+=64;
    quad({x,y,0,u,v},{x+w,y,0,u+tw,v},{x,y+h,0,u,v+th},{x+w,y+h,0,u+tw,v+th},
         color,layer,9,0,Mix::Half);
}
void aimHud(){
    if(motion.AimWeight>=128 || motion.ActionTicks)hudSprite(144,104,32,32,0,0,32,32,1,0xb0b0b0);
    if(!motion.HudTicks)return;
    int value=motion.Rounds,segments=(24*motion.Gauge+65)/66;
    // Leave the top scanlines clear for the capture's CPU/RAM label.
    constexpr int top=23;
    hudSprite(227,top,80,22,0,36,64,18,4);
    hudSprite(237,top+1,30,13,32,0,30,13,2);
    for(int x=241;x>=229;x-=6){
        const int digit=value%10;
        hudSprite(x,top+14,5,7,32+(digit%5)*6,14+(digit/5)*7,5,7,1);
        value/=10;
    }
    hudSprite(250,top+17,52,3,0,32,52,3,3,0x181818);
    if(segments)hudSprite(250,top+17,2*segments,3,0,32,2*segments,3,1);
}
// Keep short flashes visible even if several simulation ticks share a frame.
struct Spark {int x,y,z,life;};
Spark sparks[8]{};
bool newFlash=false;
void effectsTick(){
    const auto& m=motion;
    for(auto& s:sparks)if(s.life>0)s.life--;
    if(m.Rounds==306){
        for(auto& s:sparks)s.life=0;
        newFlash=false;
    }
    if(!m.Shot)return;
    newFlash=true;
    sound(3);
#if defined(ENG_OBS)
    yard::setup(true);
    const int wall=470*64;
#else
    yard::setup(false);
    const int wall=954*64;
#endif
    // Project the screen centre onto the simple room or floor for a short
    // world-space particle effect that stays in place as the camera turns.
    const int dx=m.ViewSin,dz=m.ViewCos;
    const int x=yard::focusX+(dz*yard::shoulder>>10);
    const int z=yard::focusZ-(dx*yard::shoulder>>10);
    int d=2000*64;
    if(dx)d=clamp(((dx>0?wall:-wall)-x)*1024/dx,0,d);
    if(dz)d=clamp(((dz>0?wall:-wall)-z)*1024/dz,0,d);
    const int offset=(yard::centre-120)*1024/yard::lens;
    const int down=yard::tiltSin-(offset*yard::tiltCos>>10);
    const int height=yard::pivot+(yard::distance*offset>>10);
    if(down>0)d=clamp(height*1024/down,0,d);
    sparks[m.Rounds&7]={x+(dx*d>>10),height-(down*d>>10),z+(dz*d>>10),12};
    ramsyscall_printf("ENG_SHOT rounds=%d aim=%d\n",m.Rounds,m.AimWeight);
}
void renderEffects(const Pose* joints,int c,int s){
    for(const auto& particle:sparks)if(particle.life){
        auto h=yard::rotate(particle.x,particle.z);
        auto v=yard::tilt(h.x,particle.y,h.z);
        if(v.z<80*64)continue;
        auto p=yard::screen(v);
        if(p.x<1 || p.x>=319 || p.y<1 || p.y>=239)continue;
        rect(p.x-1,p.y-1,3,3,particle.life>7?0xffc06a:0x181817,5);
        if(particle.life>6)for(int j=0;j<3;++j){
            int age=13-particle.life;
            rect(p.x+age*(j-1),p.y-age*(j==1?2:1),1,2,ivory,4);
        }
    }
    if(newFlash || motion.Flash){
        const auto& socket=joints[vertices[header->vertices-1].first];
        const auto v=pose(socket,{76*64,0,12*64});
        auto p=yard::screen(yard::tilt(yard::actor.x+((v.x*c-v.y*s)>>10),
                            v.z,yard::actor.z-((v.x*s+v.y*c)>>10)));
        const int radius=(newFlash || motion.Flash==2)?14:7;
        for(int j=0;j<8;j++){
            int a=motion.Rounds*37+j*32;
            int r=radius*(4+(j*17+motion.Rounds)%5)/6;
            yard::tri({p.x,p.y},{p.x+(sn(a)*r>>10),p.y+(sn(a+64)*r>>10)},
                      {p.x+(sn(a+51)*radius>>11),p.y+(sn(a+115)*radius>>11)},0xffab51,5);
        }
        rect(p.x-3,p.y-3,7,7,0xfffce3,3);
        newFlash=false;
    }
}
void render(){
#if defined(ENG_OBS)
    if(yard::room::touring()){renderTour();return;}
#endif
    const bool creature=header->wretch();
    int frame=creature?step/2:step;
    for(int n=0;n<clip;++n)frame+=creature?(header->lengths[n]+1)/2:header->lengths[n];
    const bool walking=header->walking();
    const Pose* joints=walking?locomotionPose():animation+frame*header->joints;
    if(creature && (step&1) && step+1<header->lengths[clip]){
        for(int j=0;j<header->joints;++j)mixPose(current[j],joints[j],joints[j+header->joints],128);
        joints=current;
    }
#if defined(ENG_OBS)
#if defined(ENG_STEPS)
    const int savedYaw=motion.Yaw,savedSin=motion.ViewSin,savedCos=motion.ViewCos;
    motion.Yaw=path::cameraYaw();
    motion.ViewSin=motion.Wave(motion.Yaw);
    motion.ViewCos=motion.Wave(motion.Yaw+16384);
#endif
    yard::setup(true);
#else
    if(walking)yard::setup(replay!=nullptr);
#endif
    int viewYaw=motion.Facing-motion.Yaw;
    const int c=walking?-motion.Wave(viewYaw+16384):sine(angle+256);
    const int s=walking?-motion.Wave(viewYaw):sine(angle);
    // Bound the complete silhouette across the turntable, including raised poses.
    constexpr int lens[]={410,410,410,410,355,370,382};
    constexpr int creatureLens[]={535,504,496,560,465};
    const int focal=creature?creatureLens[clip]:lens[clip]+zoom;
    const int height=creature?78:(clip==6?80:78)+elevation;
    const int pitchC=creature?sine(elevation+256):1024,pitchS=creature?sine(elevation):0;
    for(int i=0;i<header->vertices;++i){
        const Skin& v=vertices[i];
        const Pose& m=joints[v.first];
        Vec p=pose(m,v.a);
        if(v.mix){
            Vec q=pose(joints[v.second],v.b);
            p={int16_t(blend(p.x,q.x,v.mix)),int16_t(blend(p.y,q.y,v.mix)),int16_t(blend(p.z,q.z,v.mix))};
        }
        const int side=(p.x*c-p.y*s)>>10;
        int forward=(p.x*s+p.y*c)>>10;
        if(creature){
            int up=p.z-height*64;
            p.z=int16_t(height*64+((up*pitchC+forward*pitchS)>>10));
            forward=(forward*pitchC-up*pitchS)>>10;
        }
        int depth=365*64-forward;
        const Vec dir{v.nx,v.ny,v.nz};
        const Vec n{int16_t(component(m.r,dir,0)),int16_t(component(m.r+3,dir,0)),
                    int16_t(component(m.r+6,dir,0))};
        int right=(n.x*c-n.y*s)>>10, front=(n.x*s+n.y*c)>>10;
        int key=clamp(114+((n.z*5+right*4+front*3)>>4),64,193);
        if(creature){
            int up=(n.z*pitchC+front*pitchS)>>10;
            front=(front*pitchC-n.z*pitchS)>>10;
            key=clamp(120+((up*5+right*4+front*4)>>4),65,198);
        }
        int rim=clamp(88-front,0,90);
        auto& dst=viewPoints[i];
        if(walking){
            // In the source rig positive X goes toward the character's left.
            auto at=yard::screen(yard::tilt(yard::actor.x+side,p.z,yard::actor.z-forward));
            dst.x=at.x;dst.y=at.y;
            dst.z=yard::distance-at.z;
        }else{
            dst.x=160-side*focal/depth;dst.y=120-(p.z-height*64)*focal/depth;
            dst.z=forward;
        }
        dst.color=psyqo::Color{{.r=uint8_t(key+5),.g=uint8_t(key+rim/6),.b=uint8_t(key+rim/2)}};
    }
    drawn=0;
    for(int i=0;i<header->faces;++i){
        const auto& f=faces[i];
        const auto& a=viewPoints[f.a];const auto& b=viewPoints[f.b];const auto& d=viewPoints[f.c];
        int area=(b.x-a.x)*(d.y-a.y)-(b.y-a.y)*(d.x-a.x);
        if(walking?area<=0:area>=0)continue;
        if((a.x<0&&b.x<0&&d.x<0)||(a.x>320&&b.x>320&&d.x>320)||
           (a.y<0&&b.y<0&&d.y<0)||(a.y>240&&b.y>240&&d.y>240))continue;
        auto* frag=ctx->TryReserveTexturedTriangle();
        if(!frag){++dropped;continue;}
        auto& prim=frag->primitive;
        prim=psyqo::Prim::GouraudTexturedTriangle(a.color);
        prim.setColorB(b.color).setColorC(d.color).setOpaque();
        prim.pointA=vertex({a.x,a.y});prim.pointB=vertex({b.x,b.y});prim.pointC=vertex({d.x,d.y});
        prim.uvA={f.u0,f.v0};prim.uvB={f.u1,f.v1};prim.uvC={f.u2,f.v2,0};
        prim.tpage.setPageX(f.page&1?12:5);prim.tpage.setPageY(f.page>>1);
        prim.tpage.set(psyqo::Prim::TPageAttr::Tex16Bits);
        check(ctx->Insert(*frag,clamp(126-(a.z+b.z+d.z)/151,8,246)));
        ++drawn;
    }
    if(drawn>maximum)maximum=drawn;
    if(walking){
        used=drawn;
        yard::render();
#if defined(ENG_OBS)
        dom::draw(!yard::room::mode || yard::room::mode==6?obs::frame:dom::clock);
#endif
        if(analog && !paused && !pulse){
            renderEffects(joints,c,s);
            aimHud();
        }
#if defined(ENG_STEPS)
        motion.Yaw=savedYaw;
        motion.ViewSin=savedSin;
        motion.ViewCos=savedCos;
        if(!paused)path::draw();
#endif
        // Boundary pulse is present only in the raw capture. The published
        // clip starts at the first input tick and ends before the next pulse.
        if(pulse)rect(16,24,24,24,0x00ffff,1);
        if(!analog)center(212,"ATIVE O ANALOGICO",ivory);
        else if(paused)center(212,"PAUSA",ivory);
        if(seq%12==0){
            ramsyscall_printf("ENG_WALK seq=%u x=%d z=%d blend=%d phase=%d speed=%d paused=%d hud=%d dropped=%u roadie=%d cross=%d jog=%d aim=%d yaw=%d pitch=%d\n",
                seq,motion.X,motion.Z,motion.Weight,motion.Phase,motion.Speed,int(paused),int(info),dropped,
                motion.RoadieWeight,int((previousButtons&Siege::X)!=0),motion.JogWeight,
                motion.AimWeight,motion.Yaw,motion.Pitch);
        }
        if(seq%90==0)ramsyscall_printf("ENG_WALK peak=%u scene=%u yaw=%d pitch=%d\n",maximum,yard::peak,motion.Yaw,motion.Pitch);
        return;
    }
    // Quads belong to the UI pass. Keep this backdrop in the 3D ordering table.
    for(int i=0;i<2;++i){
        auto* frag=ctx->TryReserveTexturedTriangle();
        check(frag!=nullptr);
        auto& prim=frag->primitive;
        psyqo::Color color{{.r=128,.g=128,.b=128}};
        prim=psyqo::Prim::GouraudTexturedTriangle(color);
        prim.setColorB(color).setColorC(color).setOpaque();
        prim.pointA=vertex({i*320,i*240});prim.pointB=vertex({320,0});prim.pointC=vertex({0,240});
        prim.uvA={uint8_t(i*63),uint8_t(i*63)};prim.uvB={63,0};prim.uvC={0,63,0};
        prim.tpage.setPageX(9);prim.tpage.setPageY(0);prim.tpage.set(psyqo::Prim::TPageAttr::Tex16Bits);
        check(ctx->Insert(*frag,255));
    }
    used=drawn+2;
    if(pulse)rect(16,24,24,24,0x00ffff,1);
    if(info && !pulse){
        label(14,59,creature?"WRETCH":header->lancer?"MARCUS + LANCER":"MARCUS",0xf2eee7);
        label(14,70,creature?creatureNames[clip]:names[clip],0x9fc3d1);
        number(14,218,header->faces,0xb5c2cb,3);label(38,218,"TRI",0xb5c2cb);
        if(paused)label(262,218,"PAUSED",0xb5c2cb);
    }
    if(seq%90==0)
        ramsyscall_printf("ENG_MARCUS seq=%u frame=%u fps10=%u drawn=%u peak=%u dropped=%u\n",
            seq,frame,rate10,drawn,maximum,dropped);
}
#endif
}
