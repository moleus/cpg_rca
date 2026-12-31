package demo;

interface Local {
    String title();
    default String intro() { return "demo.Local.intro:java.lang.String()"; }
}
