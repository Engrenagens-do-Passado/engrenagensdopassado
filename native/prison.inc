// Static prison geometry. All patch corners and texture pages arrive through
// the verified in-memory launcher slot. The EXE has no map data on disk.
namespace room {
constexpr unsigned bytes=160*1024;
struct Patch {
    Vec a,b,c;
    uint8_t u,v,right,bottom,cols,rows,page,palette,light,order;
};
static_assert(sizeof(Patch)==28);
const Patch* surfaces;
unsigned count,seam;
unsigned layer;
int mode, tour=-1;
bool markTour;
bool touring(){return mode==1 || mode==3 || mode==4;}
struct Grid { Point points[13*9]; unsigned mask[13*9]; };
Grid grid;
// Keep static geometry out of the skin/UI packet pool. A frame owns its
// table until that display parity's DMA fence. The actor pass keeps depth
// sorting independently, as before.
struct Background {
    static constexpr unsigned capacity=1200;
    Ps1FrameContext::ClearFragment clear;
    psyqo::OrderingTable<256> table;
    psyqo::Fragments::SimpleFragment<psyqo::Prim::TexturedTriangle> faces[capacity];
};
Background frames[2];
Background* frame;
void begin(psyqo::GPU& gpu){
    frame=&frames[gpu.getParity()&1];
    frame->table.clear();
    gpu.getNextClear(frame->clear.primitive,rgb(0x131413));
    check(ctx->BeginCamera(false,{}));
}
void submit(psyqo::GPU& gpu){
    gpu.chain(frame->clear);
    gpu.chain(frame->table);
}
void load(psyqo::GPU& gpu,const uint8_t* data){
    const auto* head=reinterpret_cast<const uint32_t*>(data);
    count=head[1];
    mode=data[16];
    seam=data[17];
    markTour=touring() && data[18]!=0;
    check(head[0]==0x41313053 && count>0 && count<=128 && mode<=6 && seam<count);
    check((seam!=0)==(mode==2 || mode>=4));
    const auto* pixels=reinterpret_cast<const uint16_t*>(data+32);
    gpu.uploadToVRAM(pixels,psyqo::Rect{576,120,64,8});
    gpu.uploadToVRAM(pixels+512,psyqo::Rect{576,128,192,384});
    surfaces=reinterpret_cast<const Patch*>(pixels+512+192*384);
    unsigned trianglesInRoom=0;
    for(unsigned i=0;i<count;++i){
        const auto& p=surfaces[i];
        check(p.cols && p.rows && p.cols<=12 && p.rows<=8 && p.page<6 && p.palette<32);
        trianglesInRoom+=p.cols*p.rows*2;
    }
    check(head[2]==trianglesInRoom);
    ramsyscall_printf("ENG_ROOM source=%u triangles=%u patches=%u mode=%d\n",head[3],head[2],count,mode);
    if(seam)ramsyscall_printf("ENG_S02 first=%u patches=%u\n",seam,count-seam);
}

// The solo shot is a continuous camera move through the static geometry.
void camera(){
    struct Key {int frame,x,y,z,yaw,pitch;};
    static constexpr Key hall[]={
        {0,0,133,-507,0,0},{95,0,144,-204,0,260},
        {171,-138,139,24,12400,640},{249,-240,130,62,16150,330},
        {350,-115,155,171,30300,510},{430,142,152,192,35200,665},
        {510,303,128,105,48000,580},{600,139,135,-70,61100,510}
    };
    static constexpr Key doorway[]={
        {0,0,121,12,15050,340},{100,196,106,64,15570,330},
        {186,400,87,128,17130,240},{263,492,87,141,18010,150},
        {352,556,106,122,17410,-300},{432,586,118,96,15700,-360},
        {505,531,100,64,14190,0},{600,328,90,86,15900,80}
    };
    static constexpr Key passage[]={
        {0,143,127,83,15530,380},{92,457,132,112,16384,800},
        {167,636,128,152,19600,600},{250,705,122,181,32900,60},
        {335,786,142,104,48200,650},{425,721,131,44,63900,800},
        {520,621,116,98,78700,700},{600,813,138,117,82000,300}
    };
    const Key* keys=mode==4?passage:mode==3?doorway:hall;
    int f=clamp(tour,0,600);
    int index=0;
    while(index<6 && f>keys[index+1].frame)++index;
    const auto &a=keys[index],&b=keys[index+1];
    int t=(f-a.frame)*1024/(b.frame-a.frame);
    int ease=(t*t>>10)*(3072-2*t)>>10;
    int yaw=a.yaw+((b.yaw-a.yaw)*ease>>10);
    motion.ViewCos=motion.Wave(yaw+16384);
    motion.ViewSin=motion.Wave(yaw);
    focusX=(a.x*1024+(b.x-a.x)*t)>>4;
    focusZ=(a.z*1024+(b.z-a.z)*t)>>4;
    pivot=(a.y*1024+(b.y-a.y)*t)>>4;
    centre=120;
    int pitch=a.pitch+((b.pitch-a.pitch)*ease>>10);
    tiltSin=motion.Wave(pitch);
    tiltCos=motion.Wave(pitch+16384);
    shoulder=distance=0;
    horizon=centre-lens*tiltSin/tiltCos;
}

unsigned reject(Point p){
    int h=p.x*lens,v=p.y*lens;
    return (p.z<24*64?1u:0u)|(h < -162*p.z?2u:0u)|(h>162*p.z?4u:0u)|
           (v<-(centre+2)*p.z?8u:0u)|(v>(242-centre)*p.z?16u:0u);
}
int side(const Point& p,int plane){
    if(plane==0)return p.z-24*64;
    // Leave guard bands around the screen. GPU coordinate limits are
    // tighter than a signed short, particularly when a wall crosses the eye.
    if(plane==1)return p.z*2+p.x;
    if(plane==2)return p.z*2-p.x;
    if(plane==3)return p.z+p.y;
    return p.z-p.y;
}
Point crossEdge(Point p,Point q,int a,int b){
    int t=(a*4096)/(a-b);
    return {p.x+((q.x-p.x)*t>>12),p.y+((q.y-p.y)*t>>12),
            p.z+((q.z-p.z)*t>>12),p.u+((q.u-p.u)*t>>12),p.v+((q.v-p.v)*t>>12)};
}
int cut(Point* dest,const Point* src,int size,int plane){
    Point p=src[size-1];
    int count=0,a=side(p,plane);
    for(int i=0;i<size;++i){
        Point q=src[i];int b=side(q,plane);
        if((a<0)!=(b<0))dest[count++]=crossEdge(p,q,a,b);
        if(b>=0)dest[count++]=q;
        a=b;p=q;
    }
    return count;
}
void emit(const Patch& s,Point a,Point b,Point c){
    if((a.x<0 && b.x<0 && c.x<0)||(a.x>319 && b.x>319 && c.x>319)||
       (a.y<0 && b.y<0 && c.y<0)||(a.y>239 && b.y>239 && c.y>239))return;
    if((a.x-b.x)*(a.y-c.y)==(a.y-b.y)*(a.x-c.x))return;
    if(triangles>=Background::capacity){++dropped;return;}
    auto& frag=frame->faces[triangles];
    auto& p=frag.primitive;
    auto shade=rgb(s.light*0x010101u);
    p=psyqo::Prim::TexturedTriangle(shade);
    p.pointA=vertex(a);p.pointB=vertex(b);p.pointC=vertex(c);
    p.uvA={uint8_t(a.u),uint8_t(a.v)};
    p.uvB={uint8_t(b.u),uint8_t(b.v)};
    p.uvC={uint8_t(c.u),uint8_t(c.v),0};
    p.clutIndex=psyqo::PrimPieces::ClutIndex(36+(s.palette&3),120+(s.palette>>2));
    p.tpage.setPageX(9+s.page%3);p.tpage.setPageY(s.page<3?1:0);
    p.tpage.set(psyqo::Prim::TPageAttr::Tex4Bits);
    // Reserve buckets 64..222 for the actor at the threshold. Exit trim
    // occludes him while the ground and far backdrop stay behind him.
    frame->table.insert(frag,layer);
    ++triangles;
}
void tile(const Patch& s,Point a,Point b,Point c,Point d,unsigned mask){
    Point corners[2][10];
    auto* v=corners[0];
    v[0]=a;v[1]=b;v[2]=d;v[3]=c;
    int size=4;
    for(int i=0;mask && i<5;++i){
        if(!(mask&(1<<i)))continue;
        auto* dst=v==corners[0]?corners[1]:corners[0];
        size=cut(dst,v,size,i);
        if(size<3)return;
        v=dst;
    }
    for(int i=0;i<size;++i){
        auto& p=v[i];
        p.x=160+p.x*lens/p.z;
        p.y=centre+p.y*lens/p.z;
        p.u=(p.u+128)>>8;p.v=(p.v+128)>>8;
    }
    for(int i=2;i<size;++i)emit(s,v[0],v[i-1],v[i]);
}
void render(){
    int eye=focusX+((motion.ViewCos*shoulder-motion.ViewSin*distance)>>10);
    bool inside=eye>=496*64;
    // Reject a whole room when its only portal is completely out of view.
    // A camera on the threshold can see both sides regardless of direction.
    bool hidden=false;
    if(seam && ab(eye-496*64)>48*64){
        int x=inside?512:480;
        hidden=(reject(world(x,0,16))&reject(world(x,288,16))&
                reject(world(x,0,208))&reject(world(x,288,208)))!=0;
    }
    for(unsigned i=0;i<count;++i){
        const Patch& s=surfaces[i];
        bool next=seam && i>=seam;
        if(hidden && inside!=next)continue;
        if(!seam)layer=s.order>250?s.order:s.order-200;
        else if(next){
            // Draw the passage behind the threshold, keeping the far opening
            // and its view at the back. The companion stands inside the room.
            layer=s.order>250?s.order:224+(s.order-228)/2;
            if(!inside && s.a.x==512 && s.b.x==512 && s.c.x==512)layer=38;
        }else{
            layer=inside?236+(s.order-228)/2:s.order-200;
            if(inside && s.a.x==480 && s.b.x==480 && s.c.x==480)layer=241;
        }
        Point a=world(s.a.x,s.a.y,s.a.z),b=world(s.b.x,s.b.y,s.b.z),c=world(s.c.x,s.c.y,s.c.z);
        Point d={b.x+c.x-a.x,b.y+c.y-a.y,b.z+c.z-a.z};
        if(reject(a)&reject(b)&reject(c)&reject(d))continue;
        int inc=s.cols+1;
        int su=4096/s.cols,sv=4096/s.rows;
        for(int y=0;y<=s.rows;++y){
            int ty=y==s.rows?4096:sv*y;
            for(int x=0;x<=s.cols;++x){
                int tx=x==s.cols?4096:su*x;
                int j=inc*y+x;
                auto& p=grid.points[j];
                p={a.x+(((b.x-a.x)*tx+(c.x-a.x)*ty)>>12),
                   a.y+(((b.y-a.y)*tx+(c.y-a.y)*ty)>>12),
                   a.z+(((b.z-a.z)*tx+(c.z-a.z)*ty)>>12),
                   s.u*256+((s.right-s.u)*tx>>4),s.v*256+((s.bottom-s.v)*ty>>4)};
                grid.mask[j]=reject(p);
                if(!x || !y)continue;
                int k=j-inc-1;
                unsigned ma=grid.mask[k],mb=grid.mask[k+1],mc=grid.mask[j-1],md=grid.mask[j];
                if(ma&mb&mc&md)continue;
                tile(s,grid.points[k],grid.points[k+1],grid.points[j-1],p,ma|mb|mc|md);
            }
        }
    }
    if(triangles>peak)peak=triangles;
}
}
