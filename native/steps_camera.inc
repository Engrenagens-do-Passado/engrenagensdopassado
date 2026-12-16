int focusX,focusZ;
#if defined(ENG_STEPS)
int rollSin=0,rollCos=1024;
#endif
int centre, pivot, distance, shoulder, tiltCos, tiltSin, horizon, sideSin, sideCos;
Point actor;

Point rotate(int x,int z){
    x-=focusX;
    z-=focusZ;
    return {((x*motion.ViewCos-z*motion.ViewSin)>>10)-shoulder,0,
            (x*motion.ViewSin+z*motion.ViewCos)>>10};
}
Point tilt(int x,int y,int z){
    int down=pivot-y;
    const int vertical=(down*tiltCos-z*tiltSin)>>10;
    const int depth=distance+((z*tiltCos+down*tiltSin)>>10);
#if defined(ENG_STEPS)
    if(rollSin)return {(x*rollCos-vertical*rollSin)>>10,
                       (x*rollSin+vertical*rollCos)>>10,depth};
#endif
    return {x,vertical,depth};
}
void setup(bool close){
    // Ease the shoulder view in on the same clock as the pose. Remove follow
    // lag at full aim to keep lateral movement clear of the screen centre.
    const int t=motion.AimWeight;
    const int a=t*t*(768-2*t)>>16;
    focusX=blend(motion.CameraX,motion.X,a);
    focusZ=blend(motion.CameraZ,motion.Z,a);
    pivot=blend((close?124:90)*64-motion.RoadieWeight*8,141*64,a);
    distance=blend((close?200:304)*64,44*64,a);
    shoulder=blend((close?45:25)*64,41*64,a);
#if defined(ENG_OBS)
    // Keep the eye inside the room, including the trip through the doorway.
    if(motion.Passage){
        int enter=clamp((motion.X-386*64)/43,0,256);
        distance=blend(distance,blend(125*64,44*64,a),enter);
        pivot=blend(pivot,141*64,enter);
    }
#if defined(ENG_STEPS)
    int pan=path::weight();
    shoulder=blend(shoulder,-31*64,pan);
    distance=blend(distance,144*64,pan);
    pivot=blend(pivot,173*64,pan);
    const int look=motion.LookWeight;
    lens=blend(206,(!motion.LookDoor && path::flyby)?int(path::flyby->lens):206,look);
    // Clear the shoulder when following the point of interest. The boom
    // stays outside the torso during the turn.
    shoulder=blend(shoulder,motion.LookDoor?40*64:84*64,look);
    distance=blend(distance,motion.LookDoor?120*64:176*64,look);
    pivot=blend(pivot,motion.LookDoor?141*64:168*64,look);
    // Camera-local shifts. Only the view moves, keeping the input and HUD stable.
    const auto& shake=path::impact;
    shoulder+=shake.right;
    pivot+=shake.up;
    lens+=blend(shake.wide,shake.focus,motion.LookDoor?0:look);
    rollSin=shake.roll?motion.Wave(shake.roll):0;
    rollCos=shake.roll?motion.Wave(shake.roll+16384):1024;
#endif
    int eyeX=focusX+((motion.ViewCos*shoulder-motion.ViewSin*distance)>>10);
    int eyeZ=focusZ-((motion.ViewSin*shoulder+motion.ViewCos*distance)>>10);
    // The angled door reaches Z=-146. Push the eye forward as it leaves
    // the open channel. Clamping only to the back wall puts the camera
    // behind the door when facing the exit along the hall.
    int through=clamp((motion.Z+180*64)/24,0,256);
    int gate=clamp((ab(eyeX)-48*64)/16,0,256);
    int eyeLimit=blend(-568*64,-105*64,through*gate>>8);
    int edge=eyeZ<-130*64?blend(68*64,466*64,through):466*64;
    int limitX=edge,limitZ=332*64;
    if(motion.Passage){
        // Keep the lens in the same chamber or in the free part of the jamb.
        bool throughDoor=motion.X>496*64;
        if(throughDoor || (eyeX>466*64 && motion.X>418*64 && ab(motion.Z-112*64)<64*64)){
            limitX=855*64;
            if(eyeX<540*64 && throughDoor && ab(motion.Z-112*64)>65*64)
                focusX+=540*64-eyeX;
            eyeLimit=eyeX<540*64?35*64:6*64;
            limitZ=eyeX<540*64?189*64:218*64;
        }
    }
    if(motion.Block && motion.X>748*64){
        edge=-565*64;limitX=4690*64;
        if(motion.X<985*64 || (eyeX<965*64 && ab(eyeZ-112*64)<86*64)){
            eyeLimit=25*64;limitZ=199*64;
        }else{
            edge=-965*64;eyeLimit=-630*64;
            limitZ=motion.Z>810*64?1280*64:851*64;
        }
    }
    focusZ+=clamp(eyeZ,eyeLimit,limitZ)-eyeZ;
    focusX+=clamp(eyeX,-edge,limitX)-eyeX;
#endif
    centre=blend(close?151:122,120,a);
    int pitch=blend(close?960:1780,0,a)-motion.Pitch;
#if defined(ENG_STEPS)
    centre=blend(centre,120,pan);
    pitch=clamp(motion.InterestTilt(blend(pitch,2240,pan))+shake.pitch,-15100,15100);
#endif
    tiltSin=motion.Wave(pitch);
    tiltCos=motion.Wave(pitch+16384);
    horizon=centre-lens*tiltSin/tiltCos;
    actor=rotate(motion.X,motion.Z);
}
