struct Input { Axes sticks; uint8_t keys, spare[3]; };
static_assert(sizeof(Input)==8);
void bounds(){
    if(motion.Block && motion.X>=562*64)return;
    // Collision envelope for the centre cell, its door and the main hall.
    motion.X=clamp(motion.X,-402*64,(motion.Passage?844:405)*64);
    motion.Z=clamp(motion.Z,-539*64,318*64);
    // Keep the actor in front of the four columns and the bent door.
    // Leave a channel through the gate in the centre of the row.
    if(motion.Z < -84*64 && ab(motion.X)>61*64){
        if(motion.CameraZ < -114*64)
            motion.X=clamp(motion.X,-65*64,65*64);
        else motion.Z=-84*64;
    }
}
void advance(const Input& input,bool active,bool recorded=true){
    const auto a=input.sticks;
#if defined(ENG_STEPS)
    int keys=active?input.keys:0;
    if(path::tick(keys,recorded))motion.Tick(0,0,0,0);
    else Engrenagens::applyActions(motion,a.lx,a.ly,a.rx,a.ry,keys&~path::timeline.blocked);
#else
    (void)recorded;
    Engrenagens::applyActions(motion,a.lx,a.ly,a.rx,a.ry,active?input.keys:0);
#endif
    bounds();
}
