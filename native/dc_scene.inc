// Bastião uses centimetres, +Z forward and a 320x240 design grid. Send the
// shared camera-space faces to Helengine before clipping and projection.
struct Part { int16_t x,y,z,w,h,d; uint32_t rgb; };
struct Bundle {
    Part parts[76];
    uint32_t magic, size, reserved[2];
    uint16_t cover[1024];
    uint8_t atlas[16 + 128*128*2];
    int16_t cues[10][7168];
};
static_assert(sizeof(Part)==16 && offsetof(Bundle,cues)==36064);
bool authorized(const Bundle& data) {
    if (data.magic != 0x32574f47 || data.size != sizeof(data.cover) ||
        data.reserved[0] || data.reserved[1]) return false;
    for (auto value : data.cover) {
        if (!value || value != (value & 31)*1057) return false;
    }
    return true;
}

Siege sim{};
const Part* parts;
const SpriteTexture* atlas;
AuthoredFrameAssembler frame;
constexpr int ivory=0xffeed3, gold=0xf79b55, ice=0x67dfea, dark=0x161c22;
int clamp(int x,int lo,int hi) {return Siege::Clamp(x,lo,hi);}
int ab(int x) {return Siege::Abs(x);}
int sn(int a) {return Siege::Sin(a);}
struct Point {int x,y,z,u,v;};
#include "bastiao_camera.inc"

ColorRgba color(int rgb) {
    return {((rgb>>16)&255)/255.f,((rgb>>8)&255)/255.f,(rgb&255)/255.f,1.f};
}
void rect(int x,int y,int w,int h,int rgb,int=4,int u=0,int v=0,int du=1,int dv=1) {
    if(w<=0 || h<=0) return;
    if(v>=64) {
        ++v; // Transparent gutter in the Dreamcast atlas.
        frame.addGlyph({2.f*x,2.f*y,2.f*w,2.f*h,u/128.f,v/128.f,
                        (u+du)/128.f,(v+dv)/128.f,atlas,color(rgb)});
    } else {
        frame.addRoundedRect({2.f*x,2.f*y,2.f*w,2.f*h,0,0,0,color(rgb),{}});
    }
}
#include "bastiao_font.inc"
void clockface(int x,int y,int seconds) {
    number(x,y,seconds/60,ivory);
    label(x+12,y,":",gold);
    number(x+18,y,seconds%60,ivory);
}
#include "bastiao_status.inc"

constexpr Matrix4x4 identity{{{1,0,0,0},{0,1,0,0},{0,0,1,0},{0,0,0,1}}};
constexpr unsigned facesPerMesh=16;
SourceVertex vertices[GeometryFrame::kMaxBatches*facesPerMesh*4];
TriangleIndex indices[facesPerMesh*2];
unsigned faces=0;

void prepareScene(const Part* scene,const SpriteTexture& texture) {
    parts=scene;
    atlas=&texture;
    for(unsigned i=0;i<facesPerMesh;i++) {
        const auto n=static_cast<uint16_t>(i*4);
        indices[i*2]={n,uint16_t(n+1),uint16_t(n+2)};
        indices[i*2+1]={n,uint16_t(n+2),uint16_t(n+3)};
    }
    sim.Begin();
    sim.Mode=Siege::Title;
    sim.Attempts=0;
}

void face(Point a,Point b,Point c,Point d,int rgb,int tile,int light,int bias=0) {
    const Point points[]={a,b,c,d};
    if(outsideCamera(points)) return;
    if(faces>=GeometryFrame::kMaxBatches*facesPerMesh) {
        frame.latchFailure(AuthoredFrameStatus::TooManyDrawables);
        return;
    }
    const int u=(tile&3)*32, v=(tile>>2)*32;
    SourceVertex* out=vertices+4*faces++;
    // Only coplanar decals need a depth offset on PVR. The PS1 ordering
    // table's positive sorting hints are irrelevant to the depth buffer.
    const float offset=bias<0?-.25f:0.f;
    for(int j=0;j<4;j++) {
        const auto& p=points[j];
        out[j]={{float(p.x),-float(p.y),-float(p.z)-offset},color(shade(rgb,light,p.z)),{},
                (u+(j==1 || j==2?31.5f:.5f))/128.f,(v+(j>=2?31.5f:.5f))/128.f};
    }
}
#include "bastiao_world.inc"

// Place the sunset beyond the foundry. The same perspective and depth test
// as the arena keep the sun behind the towers when the player turns.
void sunset() {
    static SourceVertex sky[4];
    static SourceVertex sun[17];
    static TriangleIndex fan[16];
    const float level=horizon+float(tilt*focus)/4096;
    Matrix4x4 model=identity;
    model.m[0][0]=model.m[1][1]=5700.f/focus;
    model.m[2][3]=-5700;
    const float top=std::max(121.f,223-level);
    sky[0]={{-161,top,0},color(0x493e52),{}};
    sky[1]={{161,top,0},color(0x985c51),{}};
    sky[2]={{161,90-level,0},color(0xffd294),{}};
    sky[3]={{-161,90-level,0},color(0xd88e6b),{}};
    frame.addDrawable({model,{sky,4,indices,2,false},true,{1,1,1,1},false,nullptr,true});
    if(csY<=0)return;
    model.m[2][3]=-5600;
    model.m[0][0]=model.m[1][1]=5600.f/focus;
    const float x=42.f-snY*.2f,y=175.f-level;
    sun[0]={{x,y,0},color(0xfff7d2),{}};
    for(int i=0;i<16;i++){
        const float dx=sn(i*16)/80.f,dy=sn(i*16+64)/80.f;
        sun[i+1]={{x+dx,y+dy,0},color(dy<0?0xffb86c:0xffedaa),{}};
        fan[i]={0,uint16_t(i+1),uint16_t(1+(i+1)%16)};
    }
    frame.addDrawable({model,{sun,17,fan,16,false},true,{1,1,1,1},false,nullptr,true});
}

constexpr BattleHints dcHints{
    "A CORRER  /  A JUNTO AO MURO","A  COBERTURA","VIAJAR NO DENTE   /   B SOLTAR",
    "L ESPIAR   R PULSO   B SOLTAR","RESISTA   /   X TROCAR OMBRO",
    "Y   /   ABRIR LACRE","Y   /   EXTRAIR"};

void hud(bool connected) {
    if(!connected) {
        rect(26,92,268,54,dark);
        center(105,"CONTROLE DESCONECTADO",gold);
        center(125,"CONECTE O CONTROLE NA PORTA 1",ivory);
    } else if(sim.Mode==Siege::Title) {
        rect(0,0,320,31,dark);
        label(20,14,"ENGRENAGENS   /   DISTRITO 07",gold);
        label(248,14,"DREAMCAST",ice);
        rect(16,118,197,56,dark);
        rect(16,118,4,56,gold);
        label(30,127,"BASTIAO",ivory,4);
        label(31,160,"FRENTE DO NORTE",gold);
        rect(0,185,320,55,dark);
        center(195,"START   >   ENTRAR",ivory,2);
        center(217,"ATIVE A E B   /   SAIA PELO NORTE",ice);
    } else if(sim.Mode==Siege::Battle) {
        battleHud(dcHints);
    } else {
        rect(22,50,276,140,dark);
        rect(22,50,276,3,gold);
        if(sim.Mode==Siege::Pause) {
            center(63,"PAUSA",ivory,2);
            center(88,"ANALOGICO MOVER   /   DIRECIONAL CAMERA",ice);
            center(102,"X + ANALOGICO OLHAR   /   TOQUE X OMBRO",ivory);
            center(116,"A CORRER OU COBRIR    B SOLTAR E NIVELAR",ivory);
            center(130,"L MIRAR    R PULSO    Y INTERAGIR",ivory);
            center(146,"ABRA A E B E CHEGUE AO PORTAO NORTE",ice);
            center(170,"START  >  VOLTAR",gold);
        } else {
            center(74,sim.Mode==Siege::Won?"PORTAO ABERTO":"QUEDA",ivory,2);
            label(84,108,"TEMPO",gold);
            clockface(191,108,sim.Time/30);
            label(84,122,"TENTATIVAS",gold);
            number(203,122,sim.Attempts,ivory,3);
            center(160,"A  >  JOGAR DE NOVO",ice);
        }
    }
}

AuthoredFrameStatus draw(IAuthoredFrameSink& sink,bool ready,bool connected) {
    frame.begin(640,480);
    faces=0;
    if(!ready) {
        center(99,"GEARS PC REQUIRED",gold,2);
        center(133,"USE O LANCADOR DO ENGRENAGENS",ivory);
        return frame.presentEmptyTransition(sink,color(dark));
    }
    bastiaoCamera();
    frame.setCamera({identity,32,6000,{0,0,1,1},false,true,true,false,
                     color(0xe0ab80),2.f*std::atan(120.f/focus)});
    sunset();
    hero();
    arena();
    skyline();
    // Translate the optical centre vertically while keeping the shared HUD's
    // bearings and crosshair exactly aligned with the Helengine projection.
    Matrix4x4 model=identity;
    model.m[1][2]=float(horizon-120)/focus;
    for(unsigned i=0;i<faces;i+=facesPerMesh) {
        const unsigned n=std::min(faces-i,facesPerMesh);
        MeshView mesh{vertices+4*i,uint16_t(4*n),indices,uint16_t(2*n),false,true};
        frame.addDrawable({model,mesh,true,{1,1,1,1},false,atlas,true});
    }
    hud(connected);
    return frame.present(sink);
}
