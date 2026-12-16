// Shared Helengine frame sink for live controls and the deterministic replay.
alignas(16) T3DVertPacked vertices[4096];
uint16_t indices[3072];

struct Frame {
    unsigned used,first,count;
    void (*diagnostics)()=nullptr;
    uint64_t nextFrame=0;
    void waitTick(){
        uint64_t now=get_ticks_us();
        if(nextFrame && now<nextFrame)wait_ms((nextFrame-now)/1000);
        now=get_ticks_us();
        nextFrame=now+33333;
    }
    void mark(unsigned ref){
        debugf("ENG_CLIP frame=%u\n",ref);
    }
    bool start(){
        if(!video.BeginFrame())return false;
        video.Clear();
        used=first=count=0;
        renderer.SetAuthoredCamera(identity,2*atanf(120.f/r::yard::lens),4.f/3,32,16384);
        renderer.BeginScene();
        return true;
    }
    void flush(){
        if(!count)return;
        used=(used+1)&~1u;
        auto* buffer=vertices+first/2;
        data_cache_hit_writeback(buffer,(used-first)*16);
        renderer.DrawAuthoredMesh(buffer,used-first,indices,count,identity,true,false,lights,nullptr);
        count=0; first=used;
    }
    void vertex(r::Point p,unsigned color){
        auto* xyz=t3d_vertbuffer_get_pos(vertices,used);
        xyz[0]=p.x>>4; xyz[1]=-(p.y+(r::yard::centre-120)*p.z/r::yard::lens)>>4;
        xyz[2]=-p.z>>4;
        *t3d_vertbuffer_get_color(vertices,used)=color;
        used++;
    }
    bool triangle(r::Point a,r::Point b,r::Point c,const uint8_t* rgb){
        if(count==3072)flush();
        if((used-first)%64==63)++used;
        if(used+3>8192)return false;
        unsigned color=(unsigned(rgb[0])<<24)|(rgb[1]<<16)|(rgb[2]<<8)|255;
        vertex(a,color);vertex(b,color);vertex(c,color);
        count+=3;
        return true;
    }
    void overlay(){
        flush();
        Nintendo64Ui::Begin();
    }
    bool box(int x,int y,int w,int h,const uint8_t* tint){
        Nintendo64Ui::Fill(x,y,w,h,RGBA32(tint[0],tint[1],tint[2],255));
        return true;
    }
    bool finish(){
        if(r::capturing){
            overlay();
            if(!r::hud::counter(*this,get_ticks_us()/1000))return false;
        }
        flush();
        if(diagnostics)diagnostics();
        return video.EndFrame();
    }
};
