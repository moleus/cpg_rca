package p;

import java.util.List;

class Use {
    void run(List<String> names, Text text) { text.append(names.remove(0)); }
}

class Text {
    Text append(boolean b) { return this; }
    Text append(Object o) { return this; }
}
