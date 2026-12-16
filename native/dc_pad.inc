#include "bastiao_ticks.inc"

// Helengine's Maple snapshot uses the Core button mask. One stick serves
// movement normally and fine camera control while X is held.
struct DcControls {
    bool held = false, moved = false;
    struct Sample { int buttons, x, y, lookX, lookY; };

    Sample read(Siege& game, const DreamcastGamepad& pad) {
        if (!pad.connected) {
            held = moved = false;
            return {};
        }
        int buttons = pad.buttons & (Siege::X | Siege::Circle | Siege::Triangle |
                                     Siege::Start | Siege::L2 | Siege::R2);
        const int dx = (int((pad.buttons >> 13) & 1) - int((pad.buttons >> 12) & 1))*96;
        const int dy = (int((pad.buttons >> 10) & 1) - int((pad.buttons >> 11) & 1))*96;
        int x = pad.x / 256, y = -pad.y / 255;
        const bool look = (pad.buttons & Siege::Square) != 0;
        if (look && !held) moved = false;
        if (look && (dx || dy || Siege::Radius(x,y) > 18)) moved = true;
        if (!look && held && !moved) buttons |= Siege::Square;
        held = look;
        if (buttons & Siege::Circle) buttons |= Siege::L1;
        if ((buttons & Siege::X) && game.Mode == Siege::Battle && game.Cover < 0 &&
            game.Near(game.Px,game.Pz,122) < 0) buttons |= Siege::L3;
        return look ? Sample{buttons,dx,dy,x,y} : Sample{buttons,x,y,dx,dy};
    }
};
