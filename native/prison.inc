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
unsigned count,layer;
int tour=-1;
#ifdef ENG_HALL
// This executable accepts one self-contained room. Keep portal logic and
// the three unrelated camera paths out of the tour's resident code.
constexpr unsigned seam=0,hallStart=0;
constexpr int mode=7;
#else
unsigned seam,hallStart;
int mode;
#endif
bool markTour;
bool touring(){return mode==1 || mode==3 || mode==4 || mode==7;}
// Only this row and its predecessor are reachable by a cell. Keep the
// original camera-space coordinates for tiles crossing a clipping plane.
struct Grid {
    Point points[13*2];
    unsigned mask[13*2];
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
    Point projected[13*2];
#endif
};
// Keep static geometry out of the skin/UI packet pool. A frame owns its
// table until that display parity's DMA fence. The actor pass keeps depth
// sorting independently, as before.
struct Background {
#if defined(ENG_HALL_STREAM)
    // The fixed block tour peaks at 1450 across its 600 poses.
    static constexpr unsigned capacity=1536;
#elif defined(ENG_STEPS)
    static constexpr unsigned capacity=2000;
#else
    // Standalone S02 shares the hall view with Steps (1337 visible faces
    // in the doorway replay). Leave room for clipping at the jamb.
    static constexpr unsigned capacity=1536;
#endif
    Ps1FrameContext::ClearFragment clear;
    psyqo::OrderingTable<256> table;
    using Fragment=psyqo::Fragments::SimpleFragment<psyqo::Prim::TexturedTriangle>;
#ifdef ENG_STREAM_MOTION
    Ps1InlineFramePages<Fragment,ENG_STEPS_FACE_BASE,128,capacity> faces;
#else
    Fragment faces[capacity];
#endif
};
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
struct FramePair { Background slots[2]; Grid grid; };
FramePair* packets;
#else
Grid grid;
Background frames[2];
#endif
Background* frame;
Background& frameAt(unsigned parity){
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
    return packets->slots[parity];
#else
    return frames[parity];
#endif
}
void begin(psyqo::GPU& gpu){
    frame=&frameAt(gpu.getParity()&1);
#ifdef ENG_STREAM_MOTION
    check(frame->faces.Begin(gpu));
#endif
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
#ifdef ENG_HALL
    check(data[16]==mode && data[17]==seam && data[19]==hallStart);
#else
    mode=data[16];
    seam=data[17];
    hallStart=data[19];
#endif
    markTour=touring() && data[18]!=0;
    check(head[0]==0x41313053 && count>0 && count<=128 && mode<=8 && seam<count);
    check((seam!=0)==(mode==2 || (mode>=4 && mode<=6)));
    check(!hallStart || (seam && hallStart>seam && hallStart<count));
    const auto* pixels=reinterpret_cast<const uint16_t*>(data+32);
    gpu.uploadToVRAM(pixels,psyqo::Rect{576,120,64,8});
#ifdef ENG_HALL_STREAM
    // The texture stripes have already been sent to VRAM by the CD reader.
    surfaces=reinterpret_cast<const Patch*>(pixels+512);
#else
    gpu.uploadToVRAM(pixels+512,psyqo::Rect{576,128,192,384});
    surfaces=reinterpret_cast<const Patch*>(pixels+512+192*384);
#endif
#ifdef ENG_HALL
    // The direct tour has no second room. Its descriptors can stay in place.
    tour=0;
#elif defined(ENG_DEV32)
    // Only CPU descriptors live above bit 22. GPU source pages and both
    // packet pools stay in the linker's low DMA window.
    auto* cpuPatches=reinterpret_cast<Patch*>(0x80800000u);
    metrics::cpuOnlyBytes=count*sizeof(Patch);
    __builtin_memcpy(cpuPatches,surfaces,metrics::cpuOnlyBytes);
    surfaces=cpuPatches;
    if(mode==7)tour=0;
#endif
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
    static constexpr Key block[]={
        {0,818,123,112,16384,0},{95,1160,142,99,16384,-1070},
        {172,1420,170,24,18500,-3740},{260,1890,260,-262,13300,-1330},
        {355,2430,449,64,15420,1690},{430,3248,496,180,25200,1220},
        {517,3682,359,361,48200,1240},{600,2912,285,260,48700,1420}
    };
    const Key* keys=mode==7?block:mode==4?passage:mode==3?doorway:hall;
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


int side(const Point& p,int plane){
    if(plane==0)return p.z-24*64;
    // Leave guard bands around the screen. GPU coordinate limits are
    // tighter than a signed short, particularly when a wall crosses the eye.
    if(plane==1)return p.z*2+p.x;
    if(plane==2)return p.z*2-p.x;
    if(plane==3)return p.z+p.y;
    return p.z-p.y;
}
Point crossEdge(GridPointArg p,GridPointArg q,int a,int b){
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
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
// All cells in a patch share a texture page, palette and tint.
psyqo::Color tint;
psyqo::PrimPieces::ClutIndex palette;
psyqo::PrimPieces::TPageAttr texturePage;
#endif
void emit(const Patch& s,const Point& a,const Point& b,const Point& c){
    if((a.x<0 && b.x<0 && c.x<0)||(a.x>319 && b.x>319 && c.x>319)||
       (a.y<0 && b.y<0 && c.y<0)||(a.y>239 && b.y>239 && c.y>239))return;
    if((a.x-b.x)*(a.y-c.y)==(a.y-b.y)*(a.x-c.x))return;
#ifdef ENG_STREAM_MOTION
    auto* packet=frame->faces.Reserve(triangles);
    if(!packet){++dropped;return;}
    auto& frag=*packet;
#else
    if(triangles>=Background::capacity){++dropped;return;}
    auto& frag=frame->faces[triangles];
#endif
    auto& p=frag.primitive;
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
    p.setColor(tint);
#else
    auto shade=rgb(s.light*0x010101u);
    p=psyqo::Prim::TexturedTriangle(shade);
#endif
    p.pointA=vertex(a);p.pointB=vertex(b);p.pointC=vertex(c);
    p.uvA={uint8_t(a.u),uint8_t(a.v)};
    p.uvB={uint8_t(b.u),uint8_t(b.v)};
    p.uvC={uint8_t(c.u),uint8_t(c.v),0};
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
    p.clutIndex=palette;p.tpage=texturePage;
#else
    p.clutIndex=psyqo::PrimPieces::ClutIndex(36+(s.palette&3),120+(s.palette>>2));
    p.tpage.setPageX(9+s.page%3);p.tpage.setPageY(s.page<3?1:0);
    p.tpage.set(psyqo::Prim::TPageAttr::Tex4Bits);
#endif
    // Reserve buckets 64..222 for the actor at the threshold. Exit trim
    // occludes him while the ground and far backdrop stay behind him.
    frame->table.insert(frag,layer);
    ++triangles;
}
void projectTilePoint(Point& p){
    p.x=160+p.x*lens/p.z;
    p.y=centre+p.y*lens/p.z;
    p.u=(p.u+128)>>8;p.v=(p.v+128)>>8;
}
void orderTile(const Patch& s,const Point& a,const Point& b,const Point& c,const Point& d){
    if(hallStart && &s>=surfaces+hallStart){
        // The far room is always behind both door frames and Dom. Sort
        // its foreground cover separately from the distant walls and floor.
        int depth=(a.z+b.z+c.z+d.z)>>8;
        layer=s.order>=246?255:unsigned(244+clamp(depth>>8,0,10));
    }else if(mode>=7){
        int depth=(a.z+b.z+c.z+d.z)>>8;
        // Sort the hall per cell. Keep the floor and outer shell behind
        // props intersecting them, even on a steeply oblique view.
        if(s.order>=246)layer=s.order;
        else layer=unsigned(clamp((depth>>4)+(s.order-223)/3,2,244));
    }
}
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
// Keep clipping off the common path for four fully visible corners.
[[gnu::noinline]]
#endif
void tile(const Patch& s,GridPointArg a,GridPointArg b,GridPointArg c,GridPointArg d,unsigned mask){
    orderTile(s,a,b,c,d);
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
    for(int i=0;i<size;++i)projectTilePoint(v[i]);
    for(int i=2;i<size;++i)emit(s,v[0],v[i-1],v[i]);
}
void render(){
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
    auto& grid=packets->grid;
#endif
    const auto rooms=visibility(seam,hallStart);
    const bool inside=rooms.inside;
    unsigned visible=rooms.hideHall?hallStart:count;
    for(unsigned i=0;i<visible;++i){
        const Patch& s=surfaces[i];
        bool next=seam && i>=seam;
        if(rooms.hidden && inside!=next)continue;
        if(mode>=7)layer=s.order;
        else if(!seam)layer=s.order>250?s.order:s.order-200;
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
#if defined(ENG_STEPS) && !defined(ENG_HALL)
        // Layer 222 is the hinged panel, with its pivot at the first column.
        if(mode==8 && s.order==222 && motion.DoorTicks)
            b=hingedCorner(s.a.x,s.a.z,s.b.x,s.b.y);
#endif
        Point d={b.x+c.x-a.x,b.y+c.y-a.y,b.z+c.z-a.z};
        if(reject(a)&reject(b)&reject(c)&reject(d))continue;
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
        tint=rgb(s.light*0x010101u);
        palette=psyqo::PrimPieces::ClutIndex(36+(s.palette&3),120+(s.palette>>2));
        texturePage.setPageX(9+s.page%3).setPageY(s.page<3?1:0);
        texturePage.set(psyqo::Prim::TPageAttr::Tex4Bits);
#endif
        int su=4096/s.cols,sv=4096/s.rows;
#ifdef ENG_STEPS_STREAM
        // Keep the fractional part until the same shift as the original
        // interpolation. Align the last column with the exact patch edge.
        const int dx=(b.x-a.x)*su,dy=(b.y-a.y)*su,dz=(b.z-a.z)*su,du=(s.right-s.u)*su;
#endif
        for(int y=0;y<=s.rows;++y){
            int ty=y==s.rows?4096:sv*y;
#ifdef ENG_STEPS_STREAM
            const int ax=(c.x-a.x)*ty,ay=(c.y-a.y)*ty,az=(c.z-a.z)*ty;
            const int v=s.v*256+((s.bottom-s.v)*ty>>4);
            int px=ax,py=ay,pz=az,u=0;
#endif
            for(int x=0;x<=s.cols;++x){
                int j=(y&1)*13+x;
                auto& p=grid.points[j];
#ifdef ENG_STEPS_STREAM
                if(x==s.cols){
                    p={b.x+(ax>>12),b.y+(ay>>12),b.z+(az>>12),s.right*256,v};
                }else{
                    p={a.x+(px>>12),a.y+(py>>12),a.z+(pz>>12),s.u*256+(u>>4),v};
                    px+=dx;py+=dy;pz+=dz;u+=du;
                }
#else
                int tx=x==s.cols?4096:su*x;
                p={a.x+(((b.x-a.x)*tx+(c.x-a.x)*ty)>>12),
                   a.y+(((b.y-a.y)*tx+(c.y-a.y)*ty)>>12),
                   a.z+(((b.z-a.z)*tx+(c.z-a.z)*ty)>>12),
                   s.u*256+((s.right-s.u)*tx>>4),s.v*256+((s.bottom-s.v)*ty>>4)};
#endif
                grid.mask[j]=reject(p);
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
                if(!grid.mask[j]){
                    grid.projected[j]=p;
                    projectTilePoint(grid.projected[j]);
                }
#endif
                if(!x || !y)continue;
                int k=((y^1)&1)*13+x-1;
                unsigned ma=grid.mask[k],mb=grid.mask[k+1],mc=grid.mask[j-1],md=grid.mask[j];
                if(ma&mb&mc&md)continue;
#if defined(ENG_HALL) || defined(ENG_RECYCLE_PACKETS)
                if(!(ma|mb|mc|md)){
                    auto* v=grid.projected;
                    orderTile(s,v[k],v[k+1],v[j-1],v[j]);
                    emit(s,v[k],v[k+1],v[j]);
                    emit(s,v[k],v[j],v[j-1]);
                    continue;
                }
#endif
                tile(s,grid.points[k],grid.points[k+1],grid.points[j-1],p,ma|mb|mc|md);
            }
        }
    }
    if(triangles>peak)peak=triangles;
}
}
