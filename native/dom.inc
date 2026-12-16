// S01 companion. Keep the original skeleton and hand attachment independent
// of the player's state, drawing into the doorway layer of the static room.
namespace dom {
constexpr unsigned bytes=64*1024;
struct Data {
    uint32_t magic;
    uint16_t count,polygons,bones,keys;
    Vec node;
    uint16_t pad;
};
static_assert(sizeof(Data)==20);
const Data* data;
const Skin* mesh;
const Face* indices;
const Pose* keys;
int clock=0;
using Fragment=psyqo::Fragments::SimpleFragment<psyqo::Prim::GouraudTexturedTriangle>;
#ifdef ENG_RECYCLE_PACKETS
struct Work {
    Pose joints[80];
    Projected points[320];
    Fragment buffers[2][320];
    psyqo::Fragments::SimpleFragment<psyqo::Prim::Triangle> contact[2][16];
};
Work* work;

// Called only after the final list that references this room has drained.
void close(){
    work->~Work();
    work=nullptr;
    data=nullptr;
    mesh=nullptr;
    indices=nullptr;
    keys=nullptr;
}
#else
Pose joints[80];
Projected points[320];
Fragment buffers[2][320];
psyqo::Fragments::SimpleFragment<psyqo::Prim::Triangle> contact[2][16];
#endif

void load(psyqo::GPU& gpu,const uint8_t* block){
    data=reinterpret_cast<const Data*>(block);
    check(data->magic==0x314d4f44 && data->count && data->count<=320 &&
          data->polygons && data->polygons<=480 && data->bones && data->bones<=80 && data->keys==10);
    const auto* tex=reinterpret_cast<const uint16_t*>(data+1);
    gpu.uploadToVRAM(tex,psyqo::Rect{640,120,16,2});
    tex+=32;
    for(int i=0;i<2;++i){
        gpu.uploadToVRAM(tex,psyqo::Rect{int16_t(640+64*i),0,64,120});
        tex+=64*120;
    }
    mesh=reinterpret_cast<const Skin*>(tex);
    indices=reinterpret_cast<const Face*>(mesh+data->count);
    keys=reinterpret_cast<const Pose*>(indices+data->polygons);
    check(reinterpret_cast<const uint8_t*>(keys+data->bones*data->keys)<=block+bytes);
    for(int i=0;i<data->count;++i)
        check(mesh[i].first<data->bones && mesh[i].second<data->bones);
    for(int i=0;i<data->polygons;++i){
        const Face& f=indices[i];
        check(f.a<data->count && f.b<data->count && f.c<data->count && f.page<2);
    }
    ramsyscall_printf("ENG_DOM triangles=%u bones=%u keys=%u x=%d z=%d\n",
        data->polygons,data->bones,data->keys,data->node.x,data->node.z);
}

void draw(int tick){
    using namespace yard;
#ifdef ENG_RECYCLE_PACKETS
    auto& joints=work->joints;
    auto& points=work->points;
    auto& contact=work->contact;
    auto& buffers=work->buffers;
#endif
    int x=data->node.x*64,z=data->node.z*64;
    auto origin=rotate(x,z);
    auto mid=tilt(origin.x,80*64,origin.z);
    // Reject the whole bound before interpolation and skinning.
    if(mid.z<72*64 || ab(mid.x)*lens>mid.z*160+124*64*lens ||
       ab(mid.y)*lens>mid.z*158+128*64*lens)return;
    idlePose(joints,keys,data->bones,tick);
    // For the close-up, keep the focus at the entrance from the central cell.
    int targetX=room::mode==3?0:motion.X;
    int targetZ=room::mode==3?0:motion.Z;
    int facing=motion.Bearing(targetX-x,targetZ-z);
    int yaw=motion.Bearing(motion.ViewSin,motion.ViewCos);
    int c=-motion.Wave(facing-yaw+16384),s=-motion.Wave(facing-yaw);
    for(int i=0;i<data->count;++i){
        const Skin& v=mesh[i];
        const Pose& m=joints[v.first];
        Vec p=skinPoint(joints,v);
        Point local=facingPoint(p.x,p.y,p.z,c,s);
        auto at=screen(tilt(origin.x+local.x,local.y+data->node.y*64,origin.z-local.z));
        Vec n={v.nx,v.ny,v.nz};
        int nx=component(m.r,n,0),ny=component(m.r+3,n,0),nz=component(m.r+6,n,0);
        int right=(nx*c-ny*s)>>10,front=(nx*s+ny*c)>>10;
        int keyLight=clamp(106+((nz*6+right*4+front*2)>>4),56,185);
        int rim=clamp(83-front,0,87);
        points[i]={at.x,at.y,at.z,psyqo::Color{{.r=uint8_t(keyLight+rim/2),
            .g=uint8_t(keyLight+rim/2),.b=uint8_t(keyLight+rim/3)}}};
    }
    int parity=room::frame==&room::frameAt(1);
    Point foot=project(x,0,z);
    for(int ring=0;ring<2;++ring){
        int width=ring?24:34,depth=ring?30:38;
        Point prior=project(x+width*64,0,z);
        for(int i=0;i<8;++i){
            Point next=project(x+width*sn(96+i*32)/16,0,z+depth*sn(32+i*32)/16);
            auto& packet=contact[parity][ring*8+i];
            packet.primitive=psyqo::Prim::Triangle(rgb(ring?0x282824:0x42433e));
            packet.primitive.setPointA(vertex(foot)).setPointB(vertex(prior)).setPointC(vertex(next));
            room::frame->table.insert(packet,242-ring);
            prior=next;
        }
    }
    auto* pool=buffers[parity];
    unsigned visible=0;
    for(int i=0;i<data->polygons;++i){
        const Face& f=indices[i];
        const auto &a=points[f.a],&b=points[f.b],&d=points[f.c];
        if((b.x-a.x)*(d.y-a.y)<=(b.y-a.y)*(d.x-a.x))continue;
        if((a.x<0&&b.x<0&&d.x<0)||(a.x>=320&&b.x>=320&&d.x>=320)||
           (a.y<0&&b.y<0&&d.y<0)||(a.y>=240&&b.y>=240&&d.y>=240))continue;
        if(visible>=320){++dropped;continue;}
        auto& packet=pool[visible++];
        auto& p=packet.primitive;
        p=psyqo::Prim::GouraudTexturedTriangle(a.color);
        p.setColorB(b.color).setColorC(d.color).setOpaque();
        p.pointA=vertex({a.x,a.y});p.pointB=vertex({b.x,b.y});p.pointC=vertex({d.x,d.y});
        p.uvA={f.u0,f.v0};p.uvB={f.u1,f.v1};p.uvC={f.u2,f.v2,0};
        p.clutIndex=psyqo::PrimPieces::ClutIndex(40,120+f.page);
        p.tpage.setPageX(10+f.page);p.tpage.setPageY(0);
        p.tpage.set(psyqo::Prim::TPageAttr::Tex4Bits);
        room::frame->table.insert(packet,clamp(150+(a.z+b.z+d.z-3*mid.z)/160,64,222));
    }
    if(seq%60==0 && visible)
        ramsyscall_printf("ENG_DOM tick=%d phase=%d visible=%u facing=%d\n",tick,tick<0?0:tick%50,visible,facing);
}
}
