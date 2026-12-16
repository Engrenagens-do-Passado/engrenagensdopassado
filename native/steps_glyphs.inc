struct Glyph {uint16_t x;uint8_t y,cell;};
struct Line {uint16_t count,rows;Glyph text[64];};
struct UI {uint32_t magic,count;Line lines[19];uint16_t atlas[64*64];};
static_assert(sizeof(Line)==260 && 840*8+sizeof(UI)<=3602*8);
static_assert(8+2064*5+sizeof(UI)<=3602*8);
const UI* ui;
