// Native materials occupy the aligned tail of play.bin. Keep the common scene
// reader, simulation, rig, camera and portal tests shared across the consoles.
namespace materials {
struct Header { uint32_t tag; uint16_t tiles,player,companion,patches,returnFirst,returnEnd; };
struct Face { uint8_t tile,u,v,side; };
struct Surface { uint8_t tile,cols,rows,light; };
static_assert(sizeof(Header)==16 && sizeof(Face)==4 && sizeof(Surface)==4);
const Face* faces[2];
const Surface* patches[3];
unsigned returnFirst,returnEnd;
uint16_t* palette;
int16_t texel[64];
surface_t images[256];
Nintendo64Renderer::MeshPart parts[128];

bool load(){
    unsigned start=(r::scene->size+7)&~7u;
    if(start+sizeof(Header)>sizeof(playData))return false;
    const auto& h=*reinterpret_cast<const Header*>(playData+start);
    if(h.tag!=0x54455831 || !h.tiles || h.tiles>255 || h.player!=r::player.rig->polygons ||
       h.companion!=r::companion.rig->polygons)return false;
    unsigned offset=(start+sizeof(Header)+4*(h.player+h.companion+h.patches)+7)&~7u;
    if(offset+512+2048*h.tiles>sizeof(playData))return false;
    faces[0]=reinterpret_cast<const Face*>(&h+1);
    faces[1]=faces[0]+h.player;
    for(int i=0;i<h.player+h.companion;++i){
        const auto& f=faces[0][i];
        if(f.tile>=h.tiles || (f.side!=8 && f.side!=16) || f.u+f.side>64 || f.v+f.side>32)return false;
    }
    auto* entries=reinterpret_cast<const Surface*>(faces[1]+h.companion);
    unsigned n=0;
    for(int s=0;s<3;++s){
        patches[s]=entries+n;
        n+=*reinterpret_cast<const uint16_t*>(r::rooms[s]);
        if(n>h.patches)return false;
    }
    if(n!=h.patches || h.returnFirst>=h.returnEnd ||
       h.returnEnd>*reinterpret_cast<const uint16_t*>(r::rooms[2]))return false;
    returnFirst=h.returnFirst;
    returnEnd=h.returnEnd;
    for(unsigned i=0;i<n;++i){
        const auto& p=entries[i];
        if(!p.cols || !p.rows || p.cols>4 || p.rows>4 || p.tile+p.cols*p.rows>h.tiles)return false;
    }
    palette=reinterpret_cast<uint16_t*>(playData+offset);
    for(int i=0;i<h.tiles;++i)
        images[i]=surface_make_linear(playData+offset+512+2048*i,FMT_CI8,64,32);
    // The same texel coordinates recur on every patch. Cache the engine's
    // fixed-point UV conversion once rather than doing floating point per corner.
    for(int i=0;i<64;++i){
        T3DVertPacked pair{};
        float uv[]={i+.5f,i+.5f};
        if(!Nintendo64VertexPacking::WriteTextureCoordinates(pair,0,uv,1,1))return false;
        texel[i]=pair.stA[0];
    }
    debugf("ENG_PLAY_MATERIALS player=%d companion=%d patches=%d tiles=%d\n",h.player,h.companion,h.patches,h.tiles);
    return true;
}
}

struct TexturedFrame : Frame {
    using P=r::Point;
    unsigned tile,parts,total;
    SoundBank* mixer;
    bool active(int sector,unsigned i)const{
        // The hall has its own view back toward the old corridor. Its lintel
        // would otherwise hide the companion before the player enters.
        if(sector<2)return !r::motion.HallTicks;
        return r::motion.HallTicks || i<materials::returnFirst || i>=materials::returnEnd;
    }
    bool start(){
        if(!Frame::start())return false;
        parts=0;
        tile=256;
        rdpq_mode_tlut(TLUT_RGBA16);
        rdpq_tex_upload_tlut(materials::palette,0,256);
        return true;
    }
    void submit(){
        if(!parts)return;
        renderer.DrawAuthoredParts(materials::parts,parts,identity,true,false,lights,1);
        parts=0;
        mixer->Update();
    }
    void endTile(){
        if(!count)return;
        used=(used+1)&~1u;
        auto* batch=vertices+first/2;
        data_cache_hit_writeback(batch,(used-first)*16);
        materials::parts[parts++]={batch,used-first,indices,count,&materials::images[tile]};
        total+=count/3;
        count=0;
        first=used;
        if(parts==128)submit();
    }
    bool select(unsigned id,unsigned n){
        if(id!=tile || count+n>3072){endTile();tile=id;}
        if((used-first)%64+n>64)used+=64-(used-first)%64;
        if(used+n>8192)return false;
        count+=n;
        return true;
    }
    void uv(P p,unsigned color,int u,int v){
        auto& packed=vertices[used/2];
        auto* st=(used&1)?packed.stB:packed.stA;
        st[0]=materials::texel[u];
        st[1]=materials::texel[v];
        vertex(p,color);
    }
    bool skin(bool other,int i,P a,P b,P c){
        // The shared rig uses a downward screen Y. Cull only back faces of
        // closed character meshes. Room geometry remains double sided.
        int x=(b.x-a.x)>>2,y=(b.y-a.y)>>2,z=(b.z-a.z)>>2;
        int u=(c.x-a.x)>>2,v=(c.y-a.y)>>2,w=(c.z-a.z)>>2;
        if(int64_t(y*w-z*v)*a.x+int64_t(z*u-x*w)*a.y+int64_t(x*v-y*u)*a.z<=0)return true;
        const auto& f=materials::faces[other][i];
        if(!select(f.tile,3))return false;
        uv(a,0xffffffff,f.u+1,f.v+1);
        uv(b,0xffffffff,f.u+f.side-2,f.v+1);
        uv(c,0xffffffff,f.u+1,f.v+f.side-2);
        return true;
    }
    bool patch(int sector,int i,P a,P b,P c,P){
        const auto& p=materials::patches[sector][i];
        unsigned color=unsigned(clamp(2*p.light,0,255))*0x01010100u+255;
        P row[5],prev[5];
        for(int y=0;y<=p.rows;++y){
            for(int x=0;x<=p.cols;++x){
                auto lerp=[&](int q,int r,int s){return q+(r-q)*x/p.cols+(s-q)*y/p.rows;};
                row[x]={lerp(a.x,b.x,c.x),lerp(a.y,b.y,c.y),lerp(a.z,b.z,c.z)};
                if(!x || !y)continue;
                P tl=prev[x-1],tr=prev[x],bl=row[x-1],br=row[x];
                if(r::reject(tl)&r::reject(tr)&r::reject(bl)&r::reject(br))continue;
                if(!select(p.tile+(y-1)*p.cols+x-1,6))return false;
                uv(tl,color,0,0);uv(tr,color,63,0);uv(bl,color,0,31);
                uv(tr,color,63,0);uv(br,color,63,31);uv(bl,color,0,31);
            }
            for(int x=0;x<=p.cols;++x)prev[x]=row[x];
        }
        return true;
    }
    void overlay(){
        endTile();
        submit();
        Nintendo64Ui::Begin();
    }
};
