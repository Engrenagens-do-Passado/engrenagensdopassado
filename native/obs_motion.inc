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
void advance(const Input& input,bool active){
    const auto a=input.sticks;
#if defined(ENG_STEPS)
    // The left PC choice is LT on Xbox and L2 on DualShock.
    int choice=((input.keys&16)?Siege::L2:0)|((input.keys&32)?Siege::R2:0);
    if(path::tick(choice,true))motion.Tick(0,0,0,0);
    else
#endif
    motion.Tick(a.lx,a.ly,a.rx,a.ry,active && (input.keys&1),active && (input.keys&8),
                active && (input.keys&32),active && (input.keys&16),
                active && (input.keys&64),active && (input.keys&128),active && (input.keys&2));
    bounds();
}
