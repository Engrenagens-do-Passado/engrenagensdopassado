// Camera-space composition shared by the textured and diagnostic renderers.
Point world(int x,int y,int z){
    Point q=rotate(x*64,z*64);
    return tilt(q.x,y*64,q.z);
}
Point facingPoint(int x,int y,int z,int c,int s){
    return {(x*c-y*s)>>10,z,(x*s+y*c)>>10};
}
// The streamed PS1 profile keeps the camera-space vertices in the grid.
// A reference avoids copying five words for each clipping plane test.
#ifdef ENG_STEPS_STREAM
using GridPointArg=const Point&;
#else
using GridPointArg=Point;
#endif
unsigned reject(GridPointArg p){
    int h=p.x*lens,v=p.y*lens;
    return (p.z<24*64?1u:0u)|(h < -162*p.z?2u:0u)|(h>162*p.z?4u:0u)|
           (v<-(centre+2)*p.z?8u:0u)|(v>(242-centre)*p.z?16u:0u);
}
bool portalHidden(int x){
    return (reject(world(x,0,16))&reject(world(x,288,16))&
            reject(world(x,0,208))&reject(world(x,288,208)))!=0;
}
struct Visibility { int eye; bool inside,hidden,hideHall; };
[[maybe_unused]] Visibility visibility(bool joined,bool hall){
    int eye=focusX+((motion.ViewCos*shoulder-motion.ViewSin*distance)>>10);
    bool inside=eye>=496*64;
    // A camera on the threshold can see both sides regardless of direction.
    bool hidden=joined && ab(eye-496*64)>48*64 && portalHidden(inside?512:480);
    return {eye,inside,hidden,hall && eye<848*64 && portalHidden(896)};
}
#if defined(ENG_STEPS) && !defined(ENG_HALL)
Point hingedCorner(int x,int z,int toX,int toY){
    int angle=motion.DoorAngle(),span=toX-x;
    return world(x+((span*motion.Wave(angle+16384))>>10),toY,z+((span*motion.Wave(angle))>>10));
}
#endif
