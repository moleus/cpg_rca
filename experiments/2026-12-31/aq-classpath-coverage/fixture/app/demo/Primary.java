package demo;

import port.Named;

final class Primary implements Local, Named {
    public String title() { return "demo.Primary.title:java.lang.String()"; }
    public String send(String s) { return "demo.Primary.send:java.lang.String(java.lang.String)"; }
    public String send(int i) { return "demo.Primary.send:java.lang.String(int)"; }
    public String echo(String s) { return "demo.Primary.echo:java.lang.String(java.lang.String)"; }
}
