package p;

import java.util.Calendar;

class Use extends java.text.DateFormat.Field {
    Use() { super("use", 0); }
    void run(int width) { select(Calendar.YEAR, width); }
    private void select(int field, int width) { }
    @Override public String toString() { return "use"; }
}
