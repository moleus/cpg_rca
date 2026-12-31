package parcel;

public class ObserveParcel {
    static void check(String root, Route r) {
        System.err.println("@@" + root);
        r.send();
        System.err.println("@@parcel.Parcel.send");
        Parcel.send(r);
    }

    public static void main(String[] args) {
        check("parcel.Air.send", new Air());
        check("parcel.Rail.send", new Rail());
        check("parcel.Van.send", new Van());
    }
}
