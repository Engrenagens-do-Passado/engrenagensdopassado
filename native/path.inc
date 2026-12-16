// Dialogue at the S01/S02 threshold. Timings are relative to the first
// gameplay tick, so the same sequence also runs when the player arrives late.
namespace path {
struct Glyph {uint16_t x;uint8_t y,cell;};
struct Line {uint16_t count,rows;Glyph text[64];};
struct UI {uint32_t magic,count;Line lines[14];uint16_t atlas[64*64];};
static_assert(sizeof(Line)==260 && 840*8+sizeof(UI)<=3602*8);
const UI* ui;
enum Route {None,Combat,Training};
Route route=None;
constexpr int prompt=294;
int elapsed=0,age=-1,response=-1,lastButtons=0;
unsigned seen=0;
bool waiting=false,done=false;

void load(psyqo::GPU& gpu,const uint8_t* track){
    ui=reinterpret_cast<const UI*>(track+840*8);
    check(ui->magic==0x31304955 && ui->count==14);
    for(const auto& line:ui->lines){
        check(line.count && line.count<=64 && line.rows>=1 && line.rows<=2);
        for(int i=0;i<line.count;++i){
            const auto& g=line.text[i];
            check(g.cell<84 && g.x<=308 && g.y<=218);
        }
    }
    // This 4-bit page replaces the viewer-only backdrop after the handoff.
    gpu.uploadToVRAM(ui->atlas,psyqo::Rect{576,0,64,64});
}

bool tick(int buttons,bool replay){
    int now=elapsed++;
    int triggers=buttons&(Siege::L2|Siege::R2);
    int edge=triggers&~lastButtons;
    lastButtons=triggers;
    if(done)return false;
    if(age<0){
        bool near=motion.X>=532*64 && ab(motion.Z-112*64)<68*64;
        if(replay?now!=202:!near)return false;
        ramsyscall_printf("ENG_PATH begin=%d x=%d z=%d\n",now,motion.X,motion.Z);
    }
    ++age;
    if(route!=None){
        ++response;
        if(response>=203){
            done=true;
            ramsyscall_printf("ENG_PATH return=%d route=%d lines=%u\n",now,int(route),seen);
            return false;
        }
    }else if(age>=prompt){
        if(!waiting){
            waiting=true;
            ramsyscall_printf("ENG_PATH prompt=%d\n",now);
        }
        if(edge && triggers!=(Siege::L2|Siege::R2)){
            route=(edge&Siege::L2)?Combat:Training;
            response=0;
            waiting=false;
            ramsyscall_printf("ENG_PATH selected=%d route=%d\n",now,int(route));
        }
    }
    // Let the last stride finish under the first line, as in the PC take.
    return age>=8;
}

int weight(){
    if(age<7 || done)return 0;
    int t=clamp((age-7)*256/59,0,256);
    if(response>20)t=clamp((72-response)*256/52,0,256);
    return t*t*(768-2*t)>>16;
}

int cameraYaw(){
    // Temporarily aim the view at Dom without feeding the pan back into the
    // analog heading. The simulation restores the original view after draw.
    int w=weight();
    if(!w)return motion.Yaw;
    // Offset the bearing by the lens shift, keeping Dom near frame centre
    // and the player's silhouette to the right of his face.
    int target=motion.Bearing(723*64-motion.X,105*64-motion.Z)+1520;
    int arc=((target-motion.Yaw+32768)&65535)-32768;
    return motion.Yaw+((arc*w)>>8);
}

// Clear the five-row performance panel on review takes. Leave the clean
// composition and the dialogue at the bottom of the image unchanged.
int promptOffset(){return info?20:0;}

void text(int index,int brightness=128){
    const Line& line=ui->lines[index];
    if(index>=6){
        seen|=1u<<(index-6);
        rect(0,line.text[0].y-2,320,15+(line.rows-1)*13,0x090b0c,4);
    }
    const uint8_t light=uint8_t(brightness);
    for(int i=0;i<line.count;++i){
        const Glyph& g=line.text[i];
        auto* frag=ctx->TryAppendTexturedQuad(1);
        if(!frag){++dropped;return;}
        auto& q=frag->primitive;
        q=psyqo::Prim::TexturedQuad(psyqo::Color{{.r=light,.g=light,.b=light}});
        q.setOpaque();
        const int y=g.y+(index<6?promptOffset():0);
        q.pointA=vertex({g.x,y});q.pointB=vertex({g.x+12,y});
        q.pointC=vertex({g.x,y+14});q.pointD=vertex({g.x+12,y+14});
        int u=g.cell%21*12,v=g.cell/21*14;
        q.uvA={uint8_t(u),uint8_t(v)};q.uvB={uint8_t(u+12),uint8_t(v)};
        q.uvC={uint8_t(u),uint8_t(v+14),0};q.uvD={uint8_t(u+12),uint8_t(v+14),0};
        q.clutIndex=psyqo::PrimPieces::ClutIndex(36,63);
        q.tpage.setPageX(9);q.tpage.setPageY(0);
        q.tpage.set(psyqo::Prim::TPageAttr::Tex4Bits);
    }
}

void draw(){
    if(done || pulse || !elapsed)return;
    auto box=[](int x,int y,int w,int h,int color,int layer){
        rect(x,y+promptOffset(),w,h,color,layer);
    };
    if(age<0){
        if(elapsed<133){
            box(89,54,142,17,0x101313,4);
            text(0,clamp((133-elapsed)*6,0,116));
        }
        return;
    }
    if(waiting){
        box(50,58,220,15,0x101314,4);
        box(50,75,109,34,0x0c1011,4);
        box(161,75,109,34,0x0c1011,4);
        box(50,73,220,1,0x74736b,3);
        text(1,106);text(2);text(3);
        for(int side=0;side<2;++side){
            int x=side?209:111;
            box(x-12,91,24,15,0x45494a,3);
            box(x-11,92,22,13,0x222627,2);
            text(4+side);
            int sign=side?1:-1,tip=side?261:58;
            box(tip-(side?7:0),83,8,2,ivory,2);
            box(tip-(side?1:0),84,2,7,ivory,2);
            for(int n=1;n<=8;++n)box(tip-sign*n,83+n,3,3,ivory,2);
            box(tip-sign*8,92,3,5,ivory,2);
        }
    }else if(response>=0){
        int first=route==Combat?10:12;
        if(response>=22 && response<146)text(first);
        if(response>=151 && response<202)text(first+1);
    }else if(age<278){
        text(age<66?6:age<134?7:age<194?8:9);
    }
}
} // namespace path
