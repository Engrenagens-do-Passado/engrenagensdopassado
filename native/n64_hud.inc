// The last pose has already been submitted. Reuse its DMA buffer for the UI.
namespace playHud {
struct Label { uint16_t w,h,x,y; };
struct Header { uint32_t tag,count; Label text[19]; };
static_assert(sizeof(Header)==160);
uint8_t* pixels[19];
bool load(){
    if(!Nintendo64RomData::Load("hud.bin",packet))return false;
    const auto& header=*reinterpret_cast<const Header*>(packet);
    if(header.tag!=0x48554432 || header.count!=19)return false;
    unsigned at=sizeof(Header)+64*54*2;
    for(int i=0;i<19;++i){
        const Label& t=header.text[i];
        if(!t.w || t.w%8 || (t.h!=13 && t.h!=26) || t.x+t.w>320 || t.y+t.h>240 ||
           at+t.w*t.h>sizeof(packet))return false;
        pixels[i]=packet+at;
        at+=t.w*t.h;
    }
    return true;
}
void label(int id,int light=128,bool accent=false){
    if(id<0 || id>=19 || !light)return;
    const auto& t=reinterpret_cast<const Header*>(packet)->text[id];
    Nintendo64Ui::Fill(t.x-2,t.y,t.w+4,t.h,RGBA32(10,11,12,185));
    auto image=surface_make_linear(pixels[id],FMT_I8,t.w,t.h);
    auto quad=Nintendo64QuadBlitGeometry::Resolve(t.w,t.h,0,0,1,1,t.x,t.y,t.w,t.h);
    const auto value=uint8_t(light*238/128);
    Nintendo64Ui::Blit(&image,quad,accent?RGBA32(250,167,94,255):RGBA32(value,value,value,255));
}
void sprite(int x,int y,int w,int h,int u,int v,int sw,int sh,uint8_t brightness=255,uint8_t alpha=255){
    auto image=surface_make_linear(packet+sizeof(Header),FMT_RGBA16,64,54);
    auto quad=Nintendo64QuadBlitGeometry::Resolve(64,54,u/64.f,v/54.f,sw/64.f,sh/54.f,x,y,w,h);
    Nintendo64Ui::Blit(&image,quad,RGBA32(brightness,brightness,brightness,alpha));
}
void gauge(int value,int segments){
    constexpr int top=23;
    sprite(227,top,80,22,0,36,64,18,255,180);
    sprite(237,top+1,30,13,32,0,30,13);
    for(int x=241;x>=229;x-=6){
        int digit=value%10;
        sprite(x,top+14,5,7,32+digit%5*6,14+digit/5*7,5,7);
        value/=10;
    }
    sprite(250,top+17,52,3,0,32,52,3,48);
    if(segments)sprite(250,top+17,2*segments,3,0,32,2*segments,3);
}
}

bool drawHud(TexturedFrame& frame){
    using Hud=Engrenagens::CampaignHud;
    const auto& m=r::motion;
    const auto view=Engrenagens::resolveHud(r::motion,r::path::timeline);
    frame.overlay();
    if(view.choice)for(int i=1;i<=5;++i)playHud::label(i,128,i==1 || i>=4);
    playHud::label(view.objective,view.light);
    playHud::label(view.notice);
    playHud::label(view.action,128,true);
    playHud::label(view.caption);
    if(Hud::Reticle(m.AimWeight,m.ActionTicks))playHud::sprite(144,104,32,32,0,0,32,32);
    if(Hud::ShowAmmo(m.HudTicks))playHud::gauge(m.Rounds,Hud::Segments(m.Gauge));
    return true;
}
