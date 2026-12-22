import java.util.*;

final class PathMassTest {
    static void require(boolean found) {
        if (!found) throw new AssertionError();
    }
    static void near(double a,double b) {
        require(Math.abs(a-b)<2e-10);
    }
    public static void main(String[] args) {
        var g=new Whole.Edges();
        g.add(1,2,"load");
        g.add(1,3,"argument");
        g.add(1,5,"voidReceiver");
        g.add(1,5,"indexedBuffer");
        g.add(2,4,"store");
        g.add(3,4,"yield");
        var empty=PathMass.walk(6,6,v->v,Set.of(),g);
        require(empty.reached()==0 && empty.residual()==0 && empty.steps()==0);
        var fork=PathMass.walk(6,6,v->v==2?0:v,Set.of(1),g);
        require(fork.reached()==4 && fork.owners()==3 && fork.steps()==3);
        near(fork.credit()[2],0);
        near(fork.credit()[3],0.15*0.85/2);
        near(fork.credit()[4],0.15*0.85*0.85);
        near(fork.credit()[5],0);
        near(fork.stopped(),Math.pow(0.85,3));
        var back=new Whole.Edges();
        back.add(4,1,"caller");
        var cycle=PathMass.walk(6,6,v->v,Set.of(1),g,back);
        near(cycle.saved(),1);
        near(cycle.credit()[1],0.15/(1-Math.pow(0.85,3)));
        require(cycle.reached()==4 && cycle.residual()<=PathMass.TOL);
        var chain=new Whole.Edges();
        for (int i=1;i<501;i++) chain.add(i,i+1,"use");
        var far=PathMass.walk(502,502,v->v,Set.of(1),chain);
        require(far.reached()==501 && far.steps()<501 && far.credit()[55]>0);
        near(far.saved()+far.residual(),1);
        var split=PathMass.walk(6,6,v->v,Set.of(3,4),g);
        near(split.credit()[4],0.15*(1+0.85)/2);
        try {
            PathMass.walk(6,6,v->v,Set.of(0),g);
            throw new AssertionError();
        } catch (IllegalArgumentException expected) {
            require("seed".equals(expected.getMessage()));
        }
    }
}
