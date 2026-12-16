// Host side of the fixed-camera opening. Skin each pose once with the shared
// campaign rules. Only indexed meshes and their materials reach the console.
#include "platform/n64/Nintendo64VertexPacking.hpp"
#include <algorithm>
#include <bit>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

#define public
#define sealed
#define class struct
#define const static constexpr
#include "../codebase/CampaignOpening.cs"
#undef const
#undef class
#undef sealed
#undef public
using Engrenagens::CampaignOpening;
using helengine::n64::Nintendo64VertexPacking;
#include "intro_layout.inc"
struct Point { int x,y,z,light; };
struct Scratch { Point view[768],screen[768]; Pose interpolated[128]; } workspace;
Scratch* scratch=&workspace;
const Pose* cameras;
int cursor;
int playbackTicks(){return CampaignOpening::Ticks;}
#include "intro_motion.inc"

namespace {
using Bytes=std::vector<uint8_t>;
static_assert(std::endian::native==std::endian::little);
void require(bool ok){
    if(!ok){std::fprintf(stderr,"Invalid N64 opening data at tick %d\n",cursor);std::exit(1);}
}
template<class T> void read(T* out,size_t n=1){require(std::fread(out,sizeof(T),n,stdin)==n);}
void word(Bytes& dest,unsigned v){dest.push_back(v>>8);dest.push_back(v);}
void put32(uint8_t* p,unsigned v){for(int i=0;i<4;i++)p[i]=v>>(24-i*8);}
struct Tile { unsigned offset; std::vector<Face> faces; std::vector<uint16_t> sources; };
struct Model {
    Actor a;
    std::vector<Skin> skin;
    std::vector<Pose> poses;
    std::vector<Tile> tiles;
    void load(){
        read(&a);
        require(a.vertices<=768 && a.joints<=128 && a.frames && a.faces<=4096);
        skin.resize(a.vertices);read(skin.data(),skin.size());
        poses.resize(a.joints*a.frames);read(poses.data(),poses.size());
        unsigned groups;read(&groups);require(groups<=a.faces);
        tiles.resize(groups);
        for(auto& t:tiles){
            unsigned n;read(&t.offset);read(&n);require(n<=1024);
            t.faces.resize(n);t.sources.resize(n);
            for(unsigned i=0;i<n;i++){
                auto& f=t.faces[i];read(&f);read(&t.sources[i]);
                require(std::max({f.a,f.b,f.c})<a.vertices && t.sources[i]<a.faces);
            }
        }
    }
};
// Each Tiny3D cache entry is local to its texture window. Share corners
// only when both the source vertex and texel match (including UV seams).
struct Batch {
    T3DVertPacked pairs[2048]{};
    unsigned keys[64]{};
    unsigned count=0;
    Bytes indices;
    void corner(unsigned i,unsigned u,unsigned v){
        unsigned key=(i<<16)|(u<<8)|v;
        unsigned slot=count&~63u;
        while(slot<count && keys[slot%64]!=key)++slot;
        word(indices,slot);
        if(slot<count)return;
        require(count<4096);
        keys[count%64]=key;
        auto& p=scratch->view[i];
        float xyz[]={float(p.x>>2),float(-p.y>>2),float(-p.z>>2)};
        float uv[]={u+.5f,v+.5f};
        unsigned light=std::clamp(p.light*4/3,0,255);
        auto& pair=pairs[count/2];
        Nintendo64VertexPacking::WriteVertex(pair,count,xyz,1,0,
            (light*15/16<<24)|(light<<16)|(light<<8)|255);
        require(Nintendo64VertexPacking::WriteTextureCoordinates(pair,count,uv,1,1));
        count++;
    }
    void emit(Bytes& frame,unsigned actor,unsigned offset){
        if(indices.empty())return;
        count=(count+1)&~1u;
        size_t start=frame.size();
        frame.resize(start+4);
        put32(frame.data()+start,(actor<<24)|offset);
        word(frame,count);word(frame,indices.size()/2);
        // Stream complete Tiny3D pairs. DMA fills a single aligned frame
        // buffer that remains untouched through the final renderer fence.
        for(unsigned i=0;i<count/2;i++){
            auto& p=pairs[i];
            for(auto v:p.posA)word(frame,v);
            word(frame,0);
            for(auto v:p.posB)word(frame,v);
            word(frame,0);
            word(frame,p.rgbaA>>16);word(frame,p.rgbaA);
            word(frame,p.rgbaB>>16);word(frame,p.rgbaB);
            for(auto v:p.stA)word(frame,v);
            for(auto v:p.stB)word(frame,v);
        }
        frame.insert(frame.end(),indices.begin(),indices.end());
        frame.resize((frame.size()+7)&~size_t(7));
        indices.clear();count=0;
    }
};
// The authored camera is immutable. Collect potentially visible faces at
// twice the output resolution. The depth pass produces no color or pixels
// for the cartridge. Retain the original faces for hardware rasterization.
constexpr int W=640,H=360;
struct Cell { float depth; int id; };
Cell coverage[H][W];
struct Projected { float x,y,z; };
Projected project(const Point& p){
    float z=1.f/float(p.z>>2);
    return {320+2*lens*(p.x>>2)*z,180-2*lens*(-p.y>>2)*z,z};
}
void cover(Projected a,Projected b,Projected c,int id){
    int x0=std::max(0,int(std::min({a.x,b.x,c.x})));
    int x1=std::min(W-1,int(std::max({a.x,b.x,c.x})));
    int y0=std::max(0,int(std::min({a.y,b.y,c.y})));
    int y1=std::min(H-1,int(std::max({a.y,b.y,c.y})));
    float bx=b.x-a.x,by=b.y-a.y,cx=c.x-a.x,cy=c.y-a.y;
    float determinant=bx*cy-cx*by;
    if(determinant==0 || x1<x0 || y1<y0)return;
    float inv=1/determinant;
    for(int y=y0;y<=y1;y++){
        float dy=y+.5f-a.y;
        for(int x=x0;x<=x1;x++){
            float dx=x+.5f-a.x;
            float u=(dx*cy-dy*cx)*inv,v=(bx*dy-by*dx)*inv;
            if(u<0 || v<0 || u+v>1)continue;
            float z=a.z+(b.z-a.z)*u+(c.z-a.z)*v;
            auto& sample=coverage[y][x];
            if(z>sample.depth)sample={z,id};
        }
    }
}
struct Candidate { const Tile* tile; unsigned id; Face face; bool visible; };
Point views[11][768];
std::vector<Candidate> candidates;
void collect(const Model& m,unsigned id){
    const Actor& a=m.a;
    if(!CampaignOpening::Active(cursor,a.first,a.end))return;
    transform(id,a,m.skin.data(),m.poses.data());
    for(unsigned i=0;i<a.vertices;i++){
        auto& p=scratch->screen[i]=scratch->view[i];
        if(p.z>=nearZ){p.x=160+p.x*lens/p.z;p.y=120+p.y*lens/p.z;}
    }
    std::copy_n(scratch->view,a.vertices,views[id]);
    for(const auto& t:m.tiles){
        for(unsigned j=0;j<t.faces.size();++j){
            if(!CampaignOpening::DrawFacet(cursor,a.kind,a.end,t.sources[j]))continue;
            auto& f=t.faces[j];
            const Point &p=scratch->screen[f.a],&q=scratch->screen[f.b],&r=scratch->screen[f.c];
            if(std::max({p.z,q.z,r.z})<nearZ)continue;
            if(std::min({p.z,q.z,r.z})>=nearZ &&
               !CampaignOpening::Visible(a.kind,p.x,p.y,q.x,q.y,r.x,r.y))continue;
            bool crossing=std::min({p.z,q.z,r.z})<nearZ;
            candidates.push_back({&t,id,f,crossing});
            if(!crossing)cover(project(views[id][f.a]),project(views[id][f.b]),
                               project(views[id][f.c]),int(candidates.size()));
        }
    }
}
void draw(Bytes& frame,const Model* models){
    candidates.clear();
    std::memset(coverage,0,sizeof(coverage));
    for(unsigned i=0;i<11;i++)collect(models[i],i);
    for(auto& row:coverage)for(const auto& p:row)
        if(p.id)candidates[p.id-1].visible=true;
    Batch batch;
    const Tile* tile=nullptr;
    unsigned id=11;
    for(const auto& c:candidates){
        if(!c.visible)continue;
        if(c.tile!=tile){
            if(tile)batch.emit(frame,id,tile->offset);
            tile=c.tile;
            if(id!=c.id){
                id=c.id;
                std::copy_n(views[id],models[id].a.vertices,scratch->view);
            }
        }
        const auto& f=c.face;
        if(batch.count%64>61)batch.count=(batch.count+63)&~63u;
        batch.corner(f.a,f.u,f.v);batch.corner(f.b,f.s,f.t);batch.corner(f.c,f.h,f.k);
    }
    if(tile)batch.emit(frame,id,tile->offset);
}
}

int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    Pose track[CampaignOpening::Ticks];read(track,CampaignOpening::Ticks);cameras=track;
    Model models[11];
    for(auto& m:models)m.load();
    Bytes data((playbackTicks()+1)*4);
    for(cursor=0;cursor<playbackTicks();cursor++){
        put32(data.data()+cursor*4,data.size());
        frameCamera();
        draw(data,models);
    }
    put32(data.data()+cursor*4,data.size());
    return std::fwrite(data.data(),1,data.size(),stdout)==data.size()?0:1;
}
