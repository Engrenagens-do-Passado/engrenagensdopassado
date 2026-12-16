struct Header {
    uint32_t magic;
    uint16_t vertices, faces, joints, clips, poses, lengths[7], lancer;
    uint8_t upperBegin, upperEnd;
    bool walking()const{return upperEnd!=0;}
    bool wretch()const{return clips==5 && !walking() && !lancer;}
};
struct Vec { int16_t x,y,z; };  // 1/64 of a mesh unit.
struct Skin { Vec a,b; uint8_t first,second,mix; int8_t nx,ny,nz; uint8_t pad[2]; };
struct Face { uint16_t a,b,c; uint8_t u0,v0,u1,v1,u2,v2,page,pad; };
struct Pose { int16_t r[9]; Vec t; };
static_assert(sizeof(Header)==32 && sizeof(Skin)==20 && sizeof(Face)==14 && sizeof(Pose)==24);
const Header* header;
const Skin* vertices;
const Face* faces;
const Pose* animation;
