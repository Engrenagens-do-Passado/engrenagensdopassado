r::Pad readPad(){
    using S=r::Siege;
    using namespace helengine::gamecube;
    PADStatus pad{};
    auto ports=ScanFirstGameCubePad(pad);
    const int b=pad.button;
    if(!IsFirstPadConnected(ports,b || pad.stickX || pad.stickY || pad.substickX ||
        pad.substickY || pad.triggerL || pad.triggerR))return {};
    int buttons=0;
    if(b&PAD_BUTTON_A)buttons|=S::X;
    if(b&PAD_BUTTON_B)buttons|=S::Circle;
    if(b&PAD_BUTTON_X)buttons|=S::Square;
    if(b&PAD_BUTTON_Y)buttons|=S::R3;
    if(b&PAD_TRIGGER_Z)buttons|=S::Select;
    if(b&PAD_BUTTON_START)buttons|=S::Start;
    if((b&PAD_TRIGGER_L) || pad.triggerL>=64)buttons|=S::L2;
    if((b&PAD_TRIGGER_R) || pad.triggerR>=64)buttons|=S::R2;
    if(b&PAD_BUTTON_UP)buttons|=1<<10;
    if(b&PAD_BUTTON_DOWN)buttons|=1<<11;
    if(b&PAD_BUTTON_LEFT)buttons|=1<<12;
    if(b&PAD_BUTTON_RIGHT)buttons|=1<<13;
    return {buttons,pad.stickX*127/80,pad.stickY*127/80,
            pad.substickX*127/65,pad.substickY*127/65};
}
