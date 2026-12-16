struct Vec {int16_t x,y,z;};
struct Pose {int16_t r[9]; Vec t;};
struct Skin {Vec a,b; uint8_t first,second,mix; int8_t nx,ny,nz; uint8_t pad[2];};
struct Face {uint16_t a,b,c; uint8_t u,v,s,t,h,k;};
struct Actor {
    uint32_t size;
    uint16_t first,end,vertices,faces,joints,frames;
    uint8_t page,kind,image,step;
};
struct Header {uint32_t magic,size; uint16_t ticks,count;};
struct Glyph {uint16_t x; uint8_t y,cell;};
struct Caption {uint16_t first,end; Glyph text[64];};
static_assert(sizeof(Caption)==260);
constexpr unsigned captionCount=11,fontBytes=128*128*2;
const Caption* captions;
unsigned seenCaptions=0;
static_assert(sizeof(Actor)==20 && sizeof(Skin)==20 && sizeof(Face)==12 && sizeof(Pose)==24);
