package parcel;

public class Observe {
    static void report(String site, String body) {
        System.out.println(site + "\t" + body);
    }
    public static void main(String[] args) {
        System.out.println("site\tbody");
        report("wide", Parcel.send(new Van()));
        report("wide", Parcel.send(new Air()));
        report("wide", Parcel.send(new Rail()));
        report("two", Parcel.seal(new Tape()));
        report("two", Parcel.seal(new Paper()));
        report("inherit", Parcel.record(new LateDesk()));
        report("concrete", Parcel.fee(new Desk()));
        report("concrete", Parcel.fee(new LateDesk()));
        report("object", Parcel.objectLabel("same runtime type"));
        report("text", Parcel.textLabel("same runtime type"));
        report("direct", Parcel.direct());
        report("deferred", Parcel.delayed());
        report("even", Parcel.even(1));
        report("odd", Parcel.odd(1));
        report("self", Parcel.self(1));
        if (Parcel.external(-1) != 4) throw new AssertionError();
        report("external", "-");
    }
}
