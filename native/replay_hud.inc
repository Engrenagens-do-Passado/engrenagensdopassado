// Draw the same action state that is hashed at simulation rate. The N64
// adapter uses the backend's UI pass, avoiding subpixel loss in T3D vertices.
namespace hud {
using Hud=Engrenagens::CampaignHud;
const uint8_t* labels=nullptr;
const uint8_t* font=nullptr;
constexpr uint8_t ink[]={236,232,215},shade[]={17,21,23},accent[]={253,163,94};
template<class Frame> struct Plane {
    void overlay(){}
    bool box(int x,int y,int w,int h,const uint8_t* tint){
        const int depth=(tint==shade?12:10)*64;
        int x0=(x-160)*depth/yard::lens,y0=(y-yard::centre)*depth/yard::lens;
        int x1=(x+w-160)*depth/yard::lens,y1=(y+h-yard::centre)*depth/yard::lens;
        Point a{x0,y0,depth},b{x1,y0,depth},c{x0,y1,depth},d{x1,y1,depth};
        auto& out=*static_cast<Frame*>(this);
        return out.triangle(a,b,c,tint) && out.triangle(b,d,c,tint);
    }
};

template<class Frame>
bool text(Frame& out,const uint8_t* str,int n,int cx,int y,const uint8_t* tint){
    int x=cx-3*n;
    if(!out.box(x-4,y-2,6*n+7,11,shade))return false;
    for(int i=0;i<n;i++,x+=6){
        const auto* glyph=font+7*(str[i]&127);
        for(int r=0;r<7;r++){
            int bits=glyph[r];
            for(int bit=0;bit<5;bit++){
                if(!(bits&(16>>bit)))continue;
                int left=bit;
                while(bit<4 && (bits&(8>>bit)))++bit;
                if(!out.box(x+left,y+r,bit-left+1,1,tint))return false;
            }
        }
    }
    return true;
}
template<class Frame>
bool counter(Frame& out,unsigned now){
    static unsigned start=0,frames=0,value=0;
    if(!frames)start=now;
    if(now-start>=500){
        value=10000*frames/(now-start);
        start=now;
        frames=0;
    }
    ++frames;
    uint8_t line[]="FPS --.-";
    if(value){
        line[4]='0'+(value/100)%10;
        line[5]='0'+(value/10)%10;
        line[7]='0'+value%10;
    }
    return text(out,line,8,32,6,ink);
}
template<class Frame>
bool label(Frame& out,int index,int cx,int y,const uint8_t* tint=ink){
    if(index<0)return true;
    if(index>=19)return false;
    const auto* s=labels+96*index;
    int n=std::strlen(reinterpret_cast<const char*>(s));
    while(n>50){
        int split=50;
        while(split && s[split]!=' ')--split;
        if(!split || !text(out,s,split,cx,y,tint))return false;
        s+=split+1;
        n-=split+1;
        y+=12;
    }
    return text(out,s,n,cx,y,tint);
}
template<class Frame>
bool draw(Frame& out){
    const auto view=Engrenagens::resolveHud(motion,path::timeline);
    bool ammo=Hud::ShowAmmo(motion.HudTicks);
    bool aim=Hud::Reticle(motion.AimWeight,motion.ActionTicks);
    if(!ammo && !aim && !view.choice && view.caption<0 && view.action<0 &&
       view.notice<0 && view.objective<0)return true;
    out.overlay();
    if(view.choice){
        if(!label(out,1,160,60,accent))return false;
        for(int i=0;i<2;i++){
            int x=111+98*i;
            if(!label(out,2+i,x,77) || !label(out,4+i,x,92,accent))return false;
        }
    }
    uint8_t faded[3];
    for(int i=0;i<3;i++)faded[i]=ink[i]*view.light/128;
    if(!label(out,view.objective,160,56,faded) || !label(out,view.notice,160,72) ||
       !label(out,view.action,160,184,accent) || !label(out,view.caption,160,204))return false;
    if(aim && (!out.box(152,120,5,1,ink) || !out.box(164,120,5,1,ink) ||
       !out.box(160,112,1,5,ink) || !out.box(160,124,1,5,ink)))return false;
    if(ammo){
        int n=motion.Rounds;
        uint8_t digits[3];
        for(int i=2;i>=0;--i){digits[i]='0'+n%10;n/=10;}
        if(!text(out,digits,3,296,16,ink) || !out.box(231,28,75,5,shade))return false;
        for(int i=0;i<Hud::Segments(motion.Gauge);i++)
            if(!out.box(233+i*3,29,2,3,ink))return false;
    }
    return true;
}
}
