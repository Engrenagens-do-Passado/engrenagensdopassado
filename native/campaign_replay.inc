// Shared Steps conformance scene. Each device supplies its own storage and
// Helengine frame sink. The gameplay camera and all skinned poses run here.
#include <cstdint>
#include <cstring>
#define public
#define sealed
#define class struct
#define const static constexpr
#include "../codebase/Siege.cs"
#include "../codebase/Walk.cs"
#include "../codebase/CampaignMenu.cs"
#include "../codebase/CampaignOpening.cs"
#include "../codebase/CampaignFlow.cs"
#undef const
#undef class
#undef sealed
#undef public
#include "steps_probe.inc"
namespace stepsProbe::yard {
#define ENG_STEPS
#include "steps_scene.inc"
#undef ENG_STEPS
}

namespace campaignReplay {
using namespace stepsProbe;
constexpr int count=2064;
constexpr unsigned capacity=896*1024;
constexpr unsigned stageCapacity=384*1024,motionCapacity=2560*1024;
struct Envelope {
    uint8_t magic[4];
    uint32_t size;
    path::InterestTrack track;
    obs::Input commands[count];
};
static_assert(sizeof(Envelope)==19024);
struct ColorFace { uint16_t a,b,c; uint8_t rgb[3],pad; };
struct Rig { uint16_t points,polygons,bones; uint8_t start,end; int16_t x,y,z,pad; };
struct Patch { int16_t a[3],b[3],c[3]; uint8_t cols,rows,hinged,pad; };
static_assert(sizeof(Rig)==16 && sizeof(ColorFace)==10 && sizeof(Patch)==22);
#include "steps_rig.inc"
int sn(int n){return Siege::Sin(n);}
#include "steps_pose.inc"
struct Actor {
    const Rig* rig;
    const Skin* mesh;
    const ColorFace* indices;
    const Pose* poses;
};
Actor player,companion;
Header info{};
Point points[1400];
Pose idle[108];
const uint8_t* rooms[3];
const Envelope* scene;
int rendered=0,executed=0;
unsigned visible=0,submitted=0;
unsigned actionChecks=0;
bool capturing=false;
Engrenagens::CampaignFlow flow{};
Engrenagens::CampaignMenu menu{};


#include "replay_pad.inc"
#include "replay_hud.inc"
struct Reader {
    const uint8_t* pos;
    const uint8_t* end;
    template<class T> const T* take(unsigned n=1){
        if(n>unsigned(end-pos)/sizeof(T))return nullptr;
        auto* p=reinterpret_cast<const T*>(pos);
        pos+=sizeof(T)*n;
        return p;
    }
    bool actor(Actor& a,int keys){
        const auto* r=a.rig=take<Rig>();
        if(!r || !r->points || r->points>1400 || !r->bones || r->bones>108 ||
           !r->polygons || r->polygons>2000 || r->start>r->end || r->end>r->bones)return false;
        a.mesh=take<Skin>(r->points);
        a.indices=take<ColorFace>(r->polygons);
        a.poses=take<Pose>(keys*r->bones);
        if(!a.mesh || !a.indices || !a.poses)return false;
        for(int i=0;i<r->points;i++)
            if(a.mesh[i].first>=r->bones || a.mesh[i].second>=r->bones)return false;
        for(int i=0;i<r->polygons;i++){
            const auto& f=a.indices[i];
            if(f.a>=r->points || f.b>=r->points || f.c>=r->points)return false;
        }
        return true;
    }
};
bool load(const uint8_t* data,bool live=false){
    scene=reinterpret_cast<const Envelope*>(data);
    if(std::memcmp(data,live?"PLY3":capturing?"VID3":"RPL3",4) || scene->size<sizeof(Envelope) ||
       scene->size>capacity || !scene->track.valid())return false;
    Reader reader{data+sizeof(Envelope),data+scene->size};
    if(!reader.actor(player,348) || !reader.actor(companion,10))return false;
    for(auto& room:rooms){
        room=reader.pos;
        auto* n=reader.take<uint16_t>();
        if(!n || !*n || *n>256)return false;
        for(int i=0;i<*n;i++){
            const auto* p=reader.take<Patch>();
            if(!p || !p->cols || !p->rows || p->cols>4 || p->rows>4 ||
               !reader.take<uint8_t>((3*p->cols*p->rows+1)&~1))return false;
        }
    }
    hud::labels=reader.take<uint8_t>(19*96);
    if(!hud::labels || reader.pos!=reader.end)return false;
    for(int i=0;i<19;i++)
        if(!hud::labels[96*i] || hud::labels[96*i+95])return false;
    info.joints=player.rig->bones;
    info.upperBegin=player.rig->start; info.upperEnd=player.rig->end;
    header=&info; animation=player.poses;
    begin(&scene->track);
    motion.RecordedPassage=!live;
    return true;
}

int reject(Point p){
    const int x=p.x*yard::lens,y=p.y*yard::lens;
    return (p.z<8*64) | ((x< -160*p.z)<<1) | ((x>160*p.z)<<2) |
           ((y< -yard::centre*p.z)<<3) | ((y>(240-yard::centre)*p.z)<<4);
}
using yard::world;
template<class Sink>
bool actor(Sink& sink,const Actor& a,const Pose* poseSet,Point anchor,int facing,int offset){
    int cosine=-motion.Wave(facing-cameraYaw+16384),sine=-motion.Wave(facing-cameraYaw);
    for(int i=0;i<a.rig->points;i++){
        Vec p=skinPoint(poseSet,a.mesh[i]);
        Point local=yard::facingPoint(p.x,p.y,p.z,cosine,sine);
        points[i]=yard::tilt(anchor.x+local.x,local.y+offset,anchor.z-local.z);
    }
    for(int i=0;i<a.rig->polygons;i++){
        const auto& f=a.indices[i];
        Point x=points[f.a],y=points[f.b],z=points[f.c];
        if(reject(x)&reject(y)&reject(z))continue;
#ifdef ENG_TEXTURED_REPLAY
        if(!sink.skin(&a==&companion,i,x,y,z))return false;
#else
        if(!sink.triangle(x,y,z,f.rgb))return false;
#endif
        submitted++;
    }
    return true;
}
template<class Sink>
bool room(Sink& sink,int sector){
    const auto* src=rooms[sector];
    const int total=*reinterpret_cast<const uint16_t*>(src);
    src+=2;
    for(int i=0;i<total;i++){
        const auto& p=*reinterpret_cast<const Patch*>(src);
        const auto* rgb=src+sizeof(Patch);
        src=rgb+((3*p.cols*p.rows+1)&~1);
#ifdef ENG_TEXTURED_REPLAY
        if(!sink.active(sector,i))continue;
#endif
        const Point a=world(p.a[0],p.a[1],p.a[2]),c=world(p.c[0],p.c[1],p.c[2]);
        Point b=world(p.b[0],p.b[1],p.b[2]);
        if(p.hinged && motion.DoorTicks)b=yard::hingedCorner(p.a[0],p.a[2],p.b[0],p.b[1]);
        const Point d{b.x+c.x-a.x,b.y+c.y-a.y,b.z+c.z-a.z};
        if(reject(a)&reject(b)&reject(c)&reject(d))continue;
#ifdef ENG_TEXTURED_REPLAY
        if(!sink.patch(sector,i,a,b,c,d))return false;
        visible|=1u<<sector;
        submitted+=2;
#else
        Point grid[5][5];
        for(int y=0;y<=p.rows;y++)for(int x=0;x<=p.cols;x++){
            auto cell=[&](int i0,int i1,int i2){return i0+(i1-i0)*x/p.cols+(i2-i0)*y/p.rows;};
            grid[y][x]={cell(a.x,b.x,c.x),cell(a.y,b.y,c.y),cell(a.z,b.z,c.z)};
            if(!x || !y)continue;
            const auto& p0=grid[y-1][x-1];const auto& p1=grid[y-1][x];
            const auto& p2=grid[y][x-1];const auto& p3=grid[y][x];
            auto* color=rgb+3*((y-1)*p.cols+x-1);
            if(reject(p0)&reject(p1)&reject(p2)&reject(p3))continue;
            if(!sink.triangle(p0,p1,p2,color) || !sink.triangle(p1,p3,p2,color))return false;
            submitted+=2;
            visible|=1u<<sector;
        }
#endif
    }
    return true;
}
// A port with a localized atlas can overload drawHud for its own frame sink.
template<class Sink>
bool drawHud(Sink& sink){return hud::draw(sink);}
template<class Sink>
bool drawScene(Sink& sink,int i){
    int s=motion.ViewSin,c=motion.ViewCos;
    motion.ViewSin=motion.Wave(cameraYaw); motion.ViewCos=motion.Wave(cameraYaw+16384);
    const auto rooms=yard::visibility(true,true);
    if(!sink.start())return false;
    if(rooms.eye<896*64 && !(rooms.hidden && rooms.inside) && !room(sink,0))return false;
    if(!(rooms.hidden && !rooms.inside) && !room(sink,1))return false;
    if(!rooms.hideHall && !room(sink,2))return false;
    const auto& r=*companion.rig;
    if(rooms.eye<896*64){
        idlePose(idle,companion.poses,r.bones,i);
        int face=motion.Bearing(motion.X-r.x*64,motion.Z-r.z*64);
        unsigned before=submitted;
        if(!actor(sink,companion,idle,yard::rotate(r.x*64,r.z*64),face,r.y*64))return false;
        if(before!=submitted)visible|=8;
    }
    unsigned before=submitted;
    if(!actor(sink,player,locomotionPose(),yard::actor,motion.Facing,0))return false;
    if(before!=submitted)visible|=16;
    motion.ViewSin=s; motion.ViewCos=c;
    if(!drawHud(sink) || !sink.finish())return false;
    ++rendered;
    return true;
}
template<class Sink>
bool run(Sink& sink){
    for(int i=0;i<count;i++){
#if defined(ENG_CAMPAIGN_PAD) || defined(ENG_REPLAY_VIDEO)
        if(capturing && i%120==0)sink.mark(4985+2*i);
#endif
        advance(scene->commands[i]);
        ++executed;
        if(!drawScene(sink,i))return false;
#if defined(ENG_CAMPAIGN_PAD) || defined(ENG_REPLAY_VIDEO)
        if(capturing)sink.waitTick();
#endif
    }
#if defined(ENG_CAMPAIGN_PAD) || defined(ENG_REPLAY_VIDEO)
    if(capturing)sink.mark(9113);
#endif
    actionChecks=Engrenagens::verifyActions();
    return actionChecks==31 && controls==3346998816u && states==4244293899u && path::route==path::Combat &&
           motion.DoorTask && motion.DoorTicks==74 && visible==31 && rendered==count;
}
#include "replay_opening.inc"
} // namespace campaignReplay
