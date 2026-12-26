package p;

import java.util.Map;

class Use implements Map.Entry<String, String>, Cloneable {
    public String getKey() { return ""; }
    public String getValue() { return ""; }
    public String setValue(String v) { return v; }
    @Override public Use clone() throws CloneNotSupportedException { return (Use) super.clone(); }
}
