// Native Helengine geometry, DCTX and ordered 2D overlays. Positions use the
// same 320 x 240 design grid as the campaign, mapped to a VGA framebuffer.
using namespace helengine::dreamcast;
namespace r=campaignReplay;
namespace yard=stepsProbe::yard;
namespace intro=r::opening;
using P=stepsProbe::Point;
using Rules=Engrenagens::CampaignMenu;
using Opening=Engrenagens::CampaignOpening;
using r::menu;
using r::flow;

struct Directory {
    char tag[4];
    unsigned size;
    struct Part {unsigned offset,length;} parts[15];
    const uint8_t* operator[](int index)const {
        return reinterpret_cast<const uint8_t*>(this)+parts[index].offset;
    }
};
const Directory& data=*reinterpret_cast<const Directory*>(session+2080);

struct Page {
    DreamcastTexture image;
    const SpriteTexture* handle()const{return &image.spriteTexture();}
    void release(){image.releaseVideoMemory();}
    void upload(int side,int format=32);
};
struct alignas(32) ScratchImage {
    uint16_t header[8],word[512*512];
} tile;
void Page::upload(int side,int format){
    const uint16_t header[]={0x4344,0x5854,2,uint16_t(format),uint16_t(side),uint16_t(side),uint16_t(side),0};
    std::memcpy(tile.header,header,16);
    image.load("campaign",reinterpret_cast<const uint8_t*>(&tile),16+2*side*side);
}
uint16_t color555(uint16_t p){return uint16_t(0x8000|((p&31)<<10)|(p&992)|((p>>10)&31));}
Page font,pages[30];
void clearPages(){
    for(auto& p:pages)p.release();
}
void prepareFont(){
    std::memset(tile.word,0,128*128*2);
    for(int c=0;c<128;c++)for(int y=0;y<7;y++)for(int x=0;x<5;x++){
        if(data[11][7*c+y]&(16>>x))tile.word[(8*(c/16)+y)*128+8*(c%16)+x]=0xffff;
    }
    tile.word[127*128+127]=0xffff;
    font.upload(128,34);
}
ColorRgba tint(unsigned rgb,float alpha=1){
    return {(rgb>>16&255)/255.f,(rgb>>8&255)/255.f,(rgb&255)/255.f,alpha};
}
struct Frame {
    DreamcastRasterRenderer renderer;
    GeometryFrame geometry{};
    AuthoredOverlayFrame ui{};
    DreamcastCameraBatch batch;
    unsigned phase=0,shown=0,skipped=0,tris=0,peakRam=0,peakVram=0,peakSound=0;
    unsigned fps=0,avgTris=0,sampleFrames=0,sampleTris=0,drawUs=0;
    uint64_t epoch=0,sample=0,start=0,cost=0;
    bool ok=true;
    void begin(int lens=206,int center=120,float nearPlane=8){
        start=timer_ns_gettime64();
        ui.orderCount=ui.glyphCount=ui.sprites.spriteCount=ui.roundedRectCount=0;
        ok=batch.begin(geometry,640,480,center*2,lens*2,64,nearPlane,4096);
    }
    void triangle(int page,P a,P b,P c,float u,float v,float s,float t,float h,float k,int light){
        const float value=std::min(light,128)/128.f;
        auto vertex=[](P p,float x,float y){
            return DreamcastCameraBatch::Vertex{p.x,p.y,p.z,(x+.5f)/256,(y+.5f)/256};
        };
        if(ok)ok=batch.append(pages[page].handle(),vertex(a,u,v),vertex(b,s,t),vertex(c,h,k),
                              {value,value,value,1});
    }
    void overlay(){}
    void quad(const Page& page,float x,float y,float w,float h,int u,int v,int sw,int sh,ColorRgba color){
        if(ui.glyphCount>=kMaxGlyphs){ok=false;return;}
        float scale=1.f/page.handle()->paddedSide;
        uint16_t i=ui.glyphCount++;
        ui.glyphs[i]={x*2,y*2,w*2,h*2,(u+.25f)*scale,(v+.25f)*scale,(u+sw-.25f)*scale,
                      (v+sh-.25f)*scale,page.handle(),color};
        ui.order[ui.orderCount++]={AuthoredOverlayKind::Glyph,i};
    }
    void rect(int x,int y,int w,int h,unsigned rgb,float opacity=1){
        quad(font,x,y,w,h,127,127,1,1,tint(rgb,opacity));
    }
    bool box(int x,int y,int w,int h,const uint8_t* c){
        rect(x,y,w,h,(c[0]<<16)|(c[1]<<8)|c[2],c==r::hud::shade?.86f:1.f);
        return ok;
    }
    void label(int x,int y,const char* str,unsigned rgb=0xffffff,int pitch=6){
        for(;*str;++str,x+=pitch){
            int c=*str&127;
            if(c!=32)quad(font,x,y,5,7,8*(c%16),8*(c/16),5,7,tint(rgb));
        }
    }
    void phaseBegin(unsigned p){
        phase=p; shown=skipped=tris=sampleFrames=sampleTris=fps=avgTris=drawUs=0;
        cost=0;
        epoch=sample=timer_ns_gettime64();
    }
    void report(unsigned tick,unsigned samples){
        status[2]=tick;status[3]=samples;status[4]=shown;status[5]=skipped;status[6]=tris;
        status[7]=peakRam;status[8]=peakVram;status[9]=peakSound;status[10]=fps;
        status[11]=(timer_ns_gettime64()-epoch)/1000000;
        status[12]=avgTris;status[13]=drawUs;status[14]=intro::seenCaptions;
        status[1]=phase;
    }
    bool present(){
        if(!ok)return false;
        char line[64];
        rect(1,1,98,28,0,.85f);
        rect(184,1,135,19,0,.85f);
        label(189,3,"CPU 100%  RAM 16 MIB");
        label(189,11,"VRAM 8 MIB AICA 2 MIB");
        if(fps)snprintf(line,sizeof(line),"FPS %u.%u  D %u",fps/10,fps%10,skipped);
        else std::strcpy(line,"FPS --.-");
        label(4,3,line,0xc2f7bc);
        snprintf(line,sizeof(line),"RAM %u K",peakRam/1024);
        label(4,11,line);
        snprintf(line,sizeof(line),"TRI %u %uMS",avgTris,(drawUs+500)/1000);
        label(4,19,line);
        if(!ok || !renderer.renderFrame(geometry,ui,{0,0,0,1}))return false;
        auto now=timer_ns_gettime64();
        cost+=now-start;
        ++shown;++sampleFrames;
        const auto diag=renderer.diagnostics();
        tris+=diag.submittedTriangles;
        sampleTris+=diag.submittedTriangles;
        if(shown==1 || !(shown%8)){
            peakRam=std::max(peakRam,unsigned(uintptr_t(mm_sbrk(0))-0x8c000000u));
            peakVram=std::max(peakVram,unsigned(8388608-diag.availableVramBytes));
            peakSound=std::max(peakSound,unsigned(2097152-snd_mem_available()));
        }
        if(now-sample>=500000000){
            fps=unsigned(sampleFrames*10000000000ull/(now-sample));
            avgTris=sampleTris/sampleFrames;
            drawUs=unsigned(cost/sampleFrames/1000);
            sampleFrames=sampleTris=0;
            cost=0;
            sample=now;
        }
        return true;
    }
} view;

// Overload the shared HUD's text primitive to use the PVR glyph pass.
bool text(Frame& frame,const uint8_t* str,int n,int cx,int y,const uint8_t* color){
    int x=cx-3*n;
    char line[51]{};
    if(n>50)return false;
    std::memcpy(line,str,n);
    frame.box(x-4,y-2,6*n+7,11,r::hud::shade);
    frame.label(x,y,line,(color[0]<<16)|(color[1]<<8)|color[2]);
    return frame.ok;
}
void prepareMenu(){
    const uint16_t* pixels=reinterpret_cast<const uint16_t*>(data[2]);
    unsigned i=0;
    for(auto [w,h]:{std::pair{320,240},{320,240},{256,256},{128,240},{256,256}}){
        int edge=w==320?512:256;
        std::memset(tile.word,0,edge*edge*2);
        for(int y=0;y<h;y++,pixels+=w)std::memcpy(tile.word+y*edge,pixels,w*2);
        pages[i++].upload(edge,34);
    }
}
void menuFrame(){
    constexpr unsigned paper=0xeee6db;
    bool title=menu.page==Rules::Title || menu.page==Rules::Loading;
    view.quad(pages[title?0:1],0,0,320,240,0,0,320,240,tint(0xe4e4e4));
    if(title){
        view.quad(pages[2],94,83,132,42,0,0,132,42,tint(paper));
        if(menu.page==Rules::Loading){
            view.quad(pages[4],149,139,22,22,176,128,40,40,tint(paper));
            view.label(139,169,"LOADING");
        }else view.label(116,138,"PRESS START",paper,8);
        return;
    }
    const auto& screen=r::title::screens[menu.page];
    bool card=menu.page==Rules::Difficulty;
    int top=card?127:111-screen.count*7;
    view.label(28,35,screen.name,paper,8);
    view.quad(pages[2],28,44,160,5,140,28,112,6,tint(0xac9b93));
    if(card)view.quad(pages[3],92,44,136,79,0,80*menu.selected,128,80,tint(paper));
    view.quad(pages[2],70,top-6,180,screen.count*14+10,0,58,240,60,tint(paper,.7f));
    for(int i=0;i<screen.count;i++){
        int y=top+14*i;
        view.quad(pages[2],80,y,160,12,140,i==menu.selected?0:14,112,12,tint(paper));
        const char* name=screen.rows[i].name;
        view.label(235-7*std::strlen(name),y+2,name,menu.Disabled(i)?0x807570:i==menu.selected?0xffffff:0xc3b5ac,7);
    }
    const char* hint=screen.rows[menu.selected].hint;
    view.label(160-3*std::strlen(hint),card?184:174,hint,paper);
    view.label(28,200,"A ACCEPT   B BACK",paper);
}
