package p;

class Use {
    int run() { return PERMISSION.find(1); }
}

class PERMISSION { static int find(int code) { return code; } }

class OTHER { static int find(int code) { return -code; } }
