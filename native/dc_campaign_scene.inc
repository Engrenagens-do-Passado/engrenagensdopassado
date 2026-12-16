// Read the same little-endian CIN2, MRC1, DOM1 and S01A records as PS1.
// Each actor has its own page because the opening reuses page numbers over time.
struct Cast {
    const intro::Actor* actor;
    const intro::Skin* skin;
    const intro::Face* faces;
    const intro::Pose* poses;
    int page;
} cast[11];

bool loadOpening(){
    const auto* h=reinterpret_cast<const intro::Header*>(data[4]);
    if(h->magic!=0x324e4943 || h->count!=11 || h->ticks<Opening::Ticks)return false;
    intro::cameras=reinterpret_cast<const intro::Pose*>(data[4]+12);
    intro::captions=reinterpret_cast<const intro::Caption*>(intro::cameras+h->ticks);
    const auto* p=reinterpret_cast<const uint8_t*>(intro::captions+11);
    int banks[9]{},index=18;
    for(auto& part:cast){
        const auto& a=*(part.actor=reinterpret_cast<const intro::Actor*>(p));
        if(a.page>=9 || !a.vertices || a.vertices>768 || a.joints>128 || !a.frames)return false;
        const auto* image=p+20;
        if(a.image){
            banks[a.page]=index;
            const auto* palette=reinterpret_cast<const uint16_t*>(image);
            for(int i=0;i<61440;++i)tile.word[i]=color555(palette[image[512+i]]);
            std::memset(tile.word+61440,0,8192);
            pages[index].upload(256);
            image+=61952;
        }
        part.page=banks[a.page];
        part.skin=reinterpret_cast<const intro::Skin*>(image);
        part.faces=reinterpret_cast<const intro::Face*>(part.skin+a.vertices);
        part.poses=reinterpret_cast<const intro::Pose*>(part.faces+a.faces);
        p+=a.size;
        if(p!=reinterpret_cast<const uint8_t*>(part.poses+a.joints*a.frames))return false;
        ++index;
    }
    const auto* pixels=reinterpret_cast<const uint16_t*>(data[4]+data.parts[4].length-32768);
    for(int i=0;i<16384;i++)tile.word[i]=uint16_t(((pixels[i]&31)>>1)<<12|0xfff);
    pages[29].upload(128,34);
    return p==data[4]+h->size;
}
namespace film {
using intro::cursor, intro::captions, intro::seenCaptions, intro::captionCount;
using intro::Glyph, intro::Caption, intro::Point, intro::nearZ, intro::view;
using CampaignOpening=Opening;
void project(Point& p){
    p.x=160+p.x*intro::lens/p.z;
    p.y=120+p.y*intro::lens/p.z;
}
void rect(int x,int y,int w,int h,unsigned rgb,int,int u=0,int v=0,int sw=0,int sh=0){
    if(sw)dc::view.quad(pages[29],x,y,w,h,u,v-128,sw,sh,tint(0xffffff));
    else dc::view.rect(x,y,w,h,rgb);
}
#include "intro_overlay.inc"
}
bool drawOpening(int tick){
    intro::cursor=tick;
    intro::frameCamera();
    view.begin(intro::lens,120,intro::nearZ/16.f);
    for(int i=0;i<11;i++){
        const auto& part=cast[i];
        const auto& a=*part.actor;
        if(!Opening::Active(tick,a.first,a.end))continue;
        intro::transform(i,a,part.skin,part.poses);
        for(int j=0;j<a.faces;j++){
            if(!Opening::DrawFacet(tick,a.kind,a.end,j))continue;
            const auto& f=part.faces[j];
            auto p=intro::scratch->view[f.a],q=intro::scratch->view[f.b],s=intro::scratch->view[f.c];
            if(p.z<intro::nearZ && q.z<intro::nearZ && s.z<intro::nearZ)continue;
            if(p.z>=intro::nearZ && q.z>=intro::nearZ && s.z>=intro::nearZ){
                auto x=p,y=q,z=s;
                film::project(x);film::project(y);film::project(z);
                if(!Opening::Visible(a.kind,x.x,x.y,y.x,y.y,z.x,z.y))continue;
            }
            view.triangle(part.page,intro::toScene(p),intro::toScene(q),intro::toScene(s),
                          f.u,f.v,f.s,f.t,f.h,f.k,(p.light+q.light+s.light)/3);
        }
    }
    film::letterbox();
    film::subtitles(tick);
    return view.present();
}

struct Surface {
    int16_t a[3],b[3],c[3];
    uint8_t u,v,right,bottom,cols,rows,page,palette,light,order;
};
struct Room {
    uint32_t magic,count,triangles,source;
    uint8_t mode,seam,pad,hall,spare[12];
    uint16_t palette[32][16];
    uint8_t atlas[384][384];
    Surface patches[128];
};
static_assert(sizeof(Surface)==28 && offsetof(Room,patches)==148512);
const Room* room(unsigned n){return reinterpret_cast<const Room*>(data[7+n]);}

struct Model {
    const r::Skin* mesh;
    const r::Face* indices;
    const r::Pose* keys;
    unsigned points,faces;
} models[2];
struct Companion {
    uint32_t magic;
    uint16_t vertices,faces,joints,frames;
    int16_t x,y,z,pad;
    uint16_t palette[2][16];
    uint8_t atlas[2][120*128];
};
const Companion* dom;
bool prepareWalk(){
    r::scene=reinterpret_cast<const r::Envelope*>(data[9]);
    if(!r::scene->track.valid())return false;
    r::header=reinterpret_cast<const r::Header*>(data[5]);
    dom=reinterpret_cast<const Companion*>(data[6]);
    if(r::header->magic!=0x3143524d || dom->magic!=0x314d4f44 ||
       r::header->faces!=767 || dom->faces!=480 || r::header->poses!=348 ||
       room(0)->triangles!=1986 || room(1)->triangles!=2132)return false;
    for(unsigned i=0;i<2;i++){
        auto& a=models[i];
        a.points=i?dom->vertices:r::header->vertices;
        a.faces=i?dom->faces:r::header->faces;
        a.mesh=i?reinterpret_cast<const r::Skin*>(dom+1):reinterpret_cast<const r::Skin*>(data[5]+32+524288);
        a.indices=reinterpret_cast<const r::Face*>(a.mesh+a.points);
        a.keys=reinterpret_cast<const r::Pose*>(a.indices+a.faces);
    }
    r::animation=models[0].keys;
    r::hud::labels=data[10]; r::hud::font=data[11];
    return true;
}
void walkTexture(unsigned bank){
    if(bank<4){
        auto* src=reinterpret_cast<const uint16_t*>(data[5]+32)+65536*bank;
        for(int i=0;i<65536;i++)tile.word[i]=color555(src[i]);
    }else if(bank<6){
        auto* src=dom->atlas[bank-4];
        auto* colors=dom->palette[bank-4];
        std::memset(tile.word,0,131072);
        for(int i=0;i<120*256;i++)tile.word[i]=color555(colors[(src[i/2]>>(4*(i&1)))&15]);
    }else{
        auto& map=*room((bank-6)/6);
        unsigned page=(bank-6)%6;
        std::memset(tile.word,0,131072);
        for(unsigned i=0;i<map.count;i++){
            auto& p=map.patches[i];
            if(p.page!=page)continue;
            auto* colors=map.palette[p.palette];
            for(int y=p.v;y<=p.bottom;y++){
                auto* line=map.atlas[y+(page<3?128:-128)]+(page%3)*128;
                for(int x=p.u;x<=p.right;x++){
                    unsigned entry=(line[x/2]>>(4*(x&1)))&15;
                    // The first CLUT entry is a hole in the prison walls.
                    tile.word[256*y+x]=entry?color555(colors[entry]):0;
                }
            }
        }
    }
    pages[bank].upload(256);
}
using r::motion;
bool hall=false;
void drawRoom(){
    hall=hall || motion.X>=1090*64;
    const auto& map=*room(hall);
    auto vis=yard::visibility(map.seam!=0,map.hall!=0);
    unsigned end=vis.hideHall?map.hall:map.count;
    // Group by page without changing the PS1 surface grid, including the vista.
    for(int page=0;page<6;page++)for(unsigned i=0;i<end;i++){
        const auto& s=map.patches[i];
        if(s.page!=page || (vis.hidden && vis.inside!=(i>=map.seam)))continue;
        auto a=yard::world(s.a[0],s.a[1],s.a[2]),b=yard::world(s.b[0],s.b[1],s.b[2]);
        auto c=yard::world(s.c[0],s.c[1],s.c[2]);
        if(hall && s.order==222 && motion.DoorTicks)b=yard::hingedCorner(s.a[0],s.a[2],s.b[0],s.b[1]);
        P d{b.x+c.x-a.x,b.y+c.y-a.y,b.z+c.z-a.z};
        if(yard::reject(a)&yard::reject(b)&yard::reject(c)&yard::reject(d))continue;
        struct Corner {P p;float u,v;unsigned mask;};
        Corner grid[2][13];
        const int du=4096/s.cols,dv=4096/s.rows;
        for(int y=0;y<=s.rows;y++)for(int x=0;x<=s.cols;x++){
            int tx=x==s.cols?4096:du*x,ty=y==s.rows?4096:dv*y;
            auto lerp=[=](int first,int right,int bottom){
                return first+(((right-first)*tx+(bottom-first)*ty)>>12);
            };
            auto& q=grid[y&1][x];
            q.p={lerp(a.x,b.x,c.x),lerp(a.y,b.y,c.y),lerp(a.z,b.z,c.z)};
            q.mask=yard::reject(q.p);
            q.u=s.u+(s.right-s.u)*tx/4096.f;q.v=s.v+(s.bottom-s.v)*ty/4096.f;
            if(!x || !y)continue;
            auto& tl=grid[1-(y&1)][x-1];auto& tr=grid[1-(y&1)][x];auto& bl=grid[y&1][x-1];
            if(tl.mask&tr.mask&bl.mask&q.mask)continue;
            int bank=(hall?12:6)+page;
            view.triangle(bank,tl.p,tr.p,bl.p,tl.u,tl.v,tr.u,tr.v,bl.u,bl.v,s.light);
            view.triangle(bank,tr.p,q.p,bl.p,tr.u,tr.v,q.u,q.v,bl.u,bl.v,s.light);
            r::visible|=hall?4:i>=map.seam?2:1;
        }
    }
}
void drawModel(unsigned index,const r::Pose* pose,P anchor,int facing,int height){
    auto& a=models[index];
    int cosine=-motion.Wave(facing-r::cameraYaw+16384),sine=-motion.Wave(facing-r::cameraYaw);
    for(unsigned i=0;i<a.points;i++){
        auto p=r::skinPoint(pose,a.mesh[i]);
        auto local=yard::facingPoint(p.x,p.y,p.z,cosine,sine);
        r::points[i]=yard::tilt(anchor.x+local.x,local.y+height,anchor.z-local.z);
    }
    for(int page=0;page<(index?2:4);page++)for(unsigned i=0;i<a.faces;i++){
        auto& f=a.indices[i];
        if(f.page!=page)continue;
        P x=r::points[f.a],y=r::points[f.b],z=r::points[f.c];
        if(r::reject(x)&r::reject(y)&r::reject(z))continue;
        view.triangle(page+4*index,x,y,z,f.u0,f.v0,f.u1,f.v1,f.u2,f.v2,128);
        r::visible|=index?8:16;
    }
}
bool drawWalk(int tick){
    view.begin(yard::lens,yard::centre);
    int s=motion.ViewSin,c=motion.ViewCos;
    motion.ViewSin=motion.Wave(r::cameraYaw);motion.ViewCos=motion.Wave(r::cameraYaw+16384);
    drawRoom();
    if(!hall){
        r::idlePose(r::idle,models[1].keys,dom->joints,tick);
        drawModel(1,r::idle,yard::rotate(dom->x*64,dom->z*64),
                  motion.Bearing(motion.X-dom->x*64,motion.Z-dom->z*64),dom->y*64);
    }
    drawModel(0,r::locomotionPose(),yard::actor,motion.Facing,0);
    motion.ViewSin=s;motion.ViewCos=c;
    return r::hud::draw(view) && view.present();
}
