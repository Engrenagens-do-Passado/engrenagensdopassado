// Shoulder camera. World and skinned coordinates use 1/64 mesh units.
namespace yard {
#if defined(ENG_OBS)
constexpr int lens=206;
#else
constexpr int lens=252;
#endif
int focusX,focusZ;
int centre, pivot, distance, shoulder, tiltCos, tiltSin, horizon, sideSin, sideCos;
Point actor;
unsigned triangles=0, peak=0;
Point rotate(int x,int z){
    x-=focusX;
    z-=focusZ;
    return {((x*motion.ViewCos-z*motion.ViewSin)>>10)-shoulder,0,
            (x*motion.ViewSin+z*motion.ViewCos)>>10};
}
Point tilt(int x,int y,int z){
    int down=pivot-y;
    return {x,(down*tiltCos-z*tiltSin)>>10,distance+((z*tiltCos+down*tiltSin)>>10)};
}
void setup(bool close){
    // Ease the shoulder view in on the same clock as the pose. Remove follow
    // lag at full aim to keep lateral movement clear of the screen centre.
    const int t=motion.AimWeight;
    const int a=t*t*(768-2*t)>>16;
    focusX=blend(motion.CameraX,motion.X,a);
    focusZ=blend(motion.CameraZ,motion.Z,a);
    pivot=blend((close?124:90)*64-motion.RoadieWeight*8,141*64,a);
    distance=blend((close?200:304)*64,44*64,a);
    shoulder=blend((close?45:25)*64,41*64,a);
#if defined(ENG_OBS)
    // Keep the eye inside the room, including the trip through the doorway.
    if(motion.Passage){
        int enter=clamp((motion.X-386*64)/43,0,256);
        distance=blend(distance,blend(125*64,44*64,a),enter);
        pivot=blend(pivot,141*64,enter);
    }
#if defined(ENG_STEPS)
    int pan=path::weight();
    shoulder=blend(shoulder,-31*64,pan);
    distance=blend(distance,144*64,pan);
    pivot=blend(pivot,173*64,pan);
#endif
    int eyeX=focusX+((motion.ViewCos*shoulder-motion.ViewSin*distance)>>10);
    int eyeZ=focusZ-((motion.ViewSin*shoulder+motion.ViewCos*distance)>>10);
    // The angled door reaches Z=-146. Push the eye forward as it leaves
    // the open channel. Clamping only to the back wall puts the camera
    // behind the door when facing the exit along the hall.
    int through=clamp((motion.Z+180*64)/24,0,256);
    int gate=clamp((ab(eyeX)-48*64)/16,0,256);
    int eyeLimit=blend(-568*64,-105*64,through*gate>>8);
    int edge=eyeZ<-130*64?blend(68*64,466*64,through):466*64;
    int limitX=edge,limitZ=332*64;
    if(motion.Passage){
        // Keep the lens in the same chamber or in the free part of the jamb.
        bool throughDoor=motion.X>496*64;
        if(throughDoor || (eyeX>466*64 && motion.X>418*64 && ab(motion.Z-112*64)<64*64)){
            limitX=855*64;
            if(eyeX<540*64 && throughDoor && ab(motion.Z-112*64)>65*64)
                focusX+=540*64-eyeX;
            eyeLimit=eyeX<540*64?35*64:6*64;
            limitZ=eyeX<540*64?189*64:218*64;
        }
    }
    focusZ+=clamp(eyeZ,eyeLimit,limitZ)-eyeZ;
    focusX+=clamp(eyeX,-edge,limitX)-eyeX;
#endif
    centre=blend(close?151:122,120,a);
    int pitch=blend(close?960:1780,0,a)-motion.Pitch;
#if defined(ENG_STEPS)
    centre=blend(centre,120,pan);
    pitch=blend(pitch,2240,pan);
#endif
    tiltSin=motion.Wave(pitch);
    tiltCos=motion.Wave(pitch+16384);
    horizon=centre-lens*tiltSin/tiltCos;
    actor=rotate(motion.X,motion.Z);
}
Point screen(Point p){
    // In the close shoulder view the back of the torso and its floor shadow
    // can pass behind the camera. Keep their projection outside the viewport.
    if(p.z<4*64)p.z=4*64;
    return {clamp(160+p.x*lens/p.z,-310,630),clamp(centre+p.y*lens/p.z,-125,365),p.z};
}
Point world(int x,int y,int z){
    Point q=rotate(x*64,z*64);
    return tilt(q.x,y*64,q.z);
}
Point project(int x,int y,int z){
    Point q=rotate(x,z);
    return screen(tilt(q.x,y,q.z));
}
psyqo::Color rgb(int color){
    return {{.r=uint8_t(color>>16),.g=uint8_t(color>>8),.b=uint8_t(color)}};
}
void tri(Point a,Point b,Point c,int shade,int bucket){
    if((a.x<0 && b.x<0 && c.x<0)||(a.x>=320 && b.x>=320 && c.x>=320)||
       (a.y<0 && b.y<0 && c.y<0)||(a.y>=240 && b.y>=240 && c.y>=240))return;
    auto* frag=ctx->TryReserveTriangle();
    if(!frag){++dropped;return;}
    frag->primitive=psyqo::Prim::Triangle(rgb(shade));
    frag->primitive.setPointA(vertex(a)).setPointB(vertex(b)).setPointC(vertex(c));
    check(ctx->Insert(*frag,bucket));
    ++triangles;
}
void panel(Point a,Point b,Point c,Point d,int shade,int bucket){
    tri(a,b,c,shade,bucket);
    tri(c,b,d,shade,bucket);
}
// Clip the four corners before perspective division. Camera rotation makes
// the old constant world-Z cut invalid for both pavement and walls.
void surface(Point a,Point b,Point c,Point d,int color,int order){
    constexpr int nearPlane=80*64;
    const Point quad[]={a,b,d,c};
    Point poly[6],p=c;
    int count=0,mask=7;
    for(const auto& q:quad){
        mask&=(q.z<nearPlane?1:0)|(q.x*3>q.z*2?2:0)|(q.x*3<-q.z*2?4:0);
    }
    if(mask)return;
    for(const auto& q:quad){
        if((p.z<nearPlane)!=(q.z<nearPlane)){
            int t=(nearPlane-p.z)*1024/(q.z-p.z);
            poly[count++]=screen({p.x+((q.x-p.x)*t>>10),p.y+((q.y-p.y)*t>>10),nearPlane});
        }
        if(q.z>=nearPlane)poly[count++]=screen(q);
        p=q;
    }
    for(int i=2;i<count;i++)tri(poly[0],poly[i-1],poly[i],color,order);
}
Point facade(int x,int y,int z){
    return world(x*sideCos+z*sideSin,y,z*sideCos-x*sideSin);
}
void wall(int x,int y,int z,int w,int h,int shade,int bucket){
    surface(facade(x,y+h,z),facade(x+w,y+h,z),facade(x,y,z),facade(x+w,y,z),shade,bucket);
}
void slab(int x,int z,int w,int d,int shade,int bucket){
    surface(world(x,0,z),world(x+w,0,z),world(x,0,z+d),world(x+w,0,z+d),shade,bucket);
}
void sky(){
    for(int i=0;i<2;i++){
        auto* f=ctx->TryReserveGouraud();
        check(f!=nullptr);
        auto& t=f->primitive;
        t=psyqo::Prim::GouraudTriangle(rgb(i?0xf2d1a3:0x566674));
        t.setColorB(rgb(0x566674)).setColorC(rgb(0xf2d1a3));
        int base=clamp(horizon+20,1,240);
        t.setPointA(vertex({i*320,i*base})).setPointB(vertex({320,0})).setPointC(vertex({0,base}));
        check(ctx->Insert(*f,255));
    }
}
void skyline(){
    // Chimneys across the valley and a closer line of buttresses.
    for(int i=-8;i<=8;i++){
        int x=i*260, h=225+((i*73)&127);
        wall(x,0,2200,244,h,0x827b74,254);
        if(i%2==0){
            wall(x+90,h,2200,58,165,0x716e6c,254);
            wall(x+80,h+150,2200,78,18,0x716e6c,254);
        }
    }
    for(int i=-6;i<=6;i++){
        int x=i*220-110;
        wall(x,0,1210,220,186,0x53585b,253);
        wall(x+10,88,1210,17,169,0x474d51,252);
        wall(x+34,158,1210,168,10,0xbd9b72,252);
        wall(x+22,186,1210,195,8,0x938778,252);
    }
}
void parapet(){
    for(int x=-960;x<960;x+=192){
        auto p=facade(x+96,50,960);
        if(p.z < -100*64 || ab(p.x)>p.z*2/3+180*64)continue;
        wall(x,0,960,192,110,0x414345,237);
        wall(x+10,18,960,172,74,0x32363a,236);
        wall(x+10,76,960,172,16,0x282e32,235);
        wall(x,102,960,192,8,0x90877c,234);
        wall(x-14,0,955,28,137,0x585856,233);
        wall(x-18,129,955,36,10,0xa39882,232);
        wall(x-8,83,955,16,25,0x201e1d,232);
        wall(x-4,87,955,8,16,0xffb661,231);
    }
}
#if defined(ENG_OBS)
#include "prison.inc"
#endif
void render(){
    triangles=0;
#if defined(ENG_OBS)
    room::render();
#else
    sky();
    for(int i=0;i<4;i++){
        sideCos=(i==0)-(i==2);
        sideSin=(i==1)-(i==3);
        // At most three sides of the surrounding architecture can be in view.
        if(sideCos*motion.ViewCos+sideSin*motion.ViewSin<-690)continue;
        skyline();
        parapet();
    }
    // Dark mortar, staggered paving, brass lane inlays and distance marks.
    panel({0,horizon},{320,horizon},{0,240},{320,240},0x303439,251);
    for(int j=-7;j<7;j++){
        int z=j*144;
        for(int i=-6;i<=5;i++){
            int x=i*192+(j&1)*96;
            auto q=world(x+96,0,z+72);
            if(q.z< -48*64 || ab(q.x)>q.z*2/3+204*64)continue;
            int tone=(i*13+j*7)&3;
            int color=0x555659+tone*0x030302;
            slab(x+1,z+1,189,141,color,250);
        }
        for(int side=-1;side<=1;side+=2){
            slab(side*204-9,z,18,144,0x292f33,248);
            slab(side*204-2,z,4,144,0xc49a63,247);
            slab(side*178-11,z+8,22,6,0xbab4a4,247);
        }
        slab(-5,z+32,10,56,0x89877e,247);
    }
    for(int i=-4;i<4;i++)for(int side=-1;side<=1;side+=2){
        slab(i*144,side*624,120,11,0xbb8b53,247);
        slab(side*544,i*144,11,120,0xbb8b53,247);
    }
#endif
    for(int ring=0;ring<2;ring++){
        int w=ring?34:52, d=ring?38:52;
        Point centre=project(motion.X,0,motion.Z);
        Point last=project(motion.X+w*64,0,motion.Z);
        for(int j=1;j<=10;j++){
            Point next=project(motion.X+w*sn(64+256*j/10)/16,0,motion.Z+d*sn(256*j/10)/16);
            tri(centre,last,next,ring?0x22272b:0x393b3e,222-ring);
            last=next;
        }
    }
    if(triangles>peak)peak=triangles;
}
}
