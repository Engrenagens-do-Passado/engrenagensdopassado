namespace Engrenagens {
    /// <summary>Right-aligned cells of the compact in-game statistics panel.</summary>
    public static class CampaignPanel {
        public const int Left = 8, Top = 14, Width = 94, Height = 56;
        public const int Rows = 5, Columns = 8;

        /// <summary>The two timing rows display tenths. A negative value means there is no sample yet.</summary>
        public static int Glyph(int row, int column, int value) {
            int end = Columns - 1;
            if (row == 1) {
                if (column >= 5) return column == 5 ? 'K' : column == 6 ? 'I' : 'B';
                end -= 4;
            }
            if (row == 4) {
                if (column >= 6) return column == 6 ? 'M' : 'S';
                end -= 3;
            }
            int place = end - column;
            if (place < 0) return ' ';
            if (value < 0) return place < 2 ? '-' : ' ';
            bool decimalPoint = row == 0 || row == 4;
            if (decimalPoint && place == 1) return '.';
            if (decimalPoint && place > 1) --place;
            for (int i = 0; i < place; ++i) value /= 10;
            if (value == 0 && place > (decimalPoint ? 1 : 0)) return ' ';
            return '0' + value % 10;
        }
    }
}
