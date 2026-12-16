// Signed stick axes use the same convention as the PC harness. Physical
// N64 travel reaches roughly 80 units. Ignore drift near the centre.
int n64Axis(int raw){
    const int magnitude=raw<0?-raw:raw;
    if(magnitude<=8)return 0;
    const int amount=magnitude>=80?127:(magnitude-8)*127/72;
    return raw<0?-amount:amount;
}
campaignReplay::Pad n64Pad(const joypad_inputs_t& pad){
    using Keys=Engrenagens::Siege;
    const auto& b=pad.btn;
    int keys=(b.a?Keys::X:0)|(b.b?Keys::Square:0)|(b.start?Keys::Start:0)|
        (b.l?Keys::L1:0)|(b.z?Keys::L2:0)|(b.r?Keys::R2:0)|
        (b.d_up?Keys::Select:0)|(b.d_down?Keys::R3:0);
    return {keys,n64Axis(pad.stick_x),n64Axis(pad.stick_y),
            (b.c_right-b.c_left)*127,(b.c_up-b.c_down)*127};
}
