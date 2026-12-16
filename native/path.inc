// Dialogue at the S01/S02 threshold. Timings are relative to the first
// gameplay tick, so the same sequence also runs when the player arrives late.
namespace path {
#include "steps_glyphs.inc"
#define pathLog ramsyscall_printf
#include "path_motion.inc"
#undef pathLog

void load(psyqo::GPU& gpu,const uint8_t* track){
    const bool packed=reinterpret_cast<const uint32_t*>(track)[0]==0x31524f44u;
    ui=reinterpret_cast<const UI*>(track+(packed?8+2064*5:840*8));
    check(ui->magic==0x32304955 && ui->count==19);
    static_assert(8+2064*5+sizeof(UI)+sizeof(InterestTrack)<=3602*8);
    const auto* channel=reinterpret_cast<const InterestTrack*>(ui+1);
    flyby=channel->valid()?channel:nullptr;
    check(!packed || flyby);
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

// Clear the five-row performance panel on review takes. Leave the clean
// composition and the dialogue at the bottom of the image unchanged.
int promptOffset(){return info?20:0;}

void text(int index,int brightness=128){
    const Line& line=ui->lines[index];
    if(index>=6 && index<14){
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
        const int y=g.y+((index<6 || (index>=14 && index!=17))?promptOffset():0);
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

#include "steps_prompt.inc"
} // namespace path
