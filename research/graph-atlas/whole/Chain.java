import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import java.util.*;
import java.io.PrintStream;

/** Exploratory only. Recover an unresolved chained collection result with one source candidate. */
final class Chain extends Carriers {
    record Proposed(int site,int receiver,String name,List<TypeMirror> actuals) {}
    final ArrayList<Proposed> proposals=new ArrayList<>();

    Chain(JavacTask task,Seeds seeds,PrintStream out,boolean dump) throws Exception {
        super(task,seeds,out,dump);
    }
    public Integer visitMethodInvocation(MethodInvocationTree t,Void v) {
        int site=super.visitMethodInvocation(t,v);
        int receiver=input(site,"unresolvedReceiver");
        if(receiver>0 && input(site,"return")==0 && t.getMethodSelect() instanceof MemberSelectTree m
            && m.getExpression() instanceof MethodInvocationTree) {
            var args=new ArrayList<TypeMirror>();
            for(var a:t.getArguments())args.add(trees.getTypeMirror(new TreePath(getCurrentPath(),a)));
            proposals.add(new Proposed(site,receiver,m.getIdentifier().toString(),args));
        }
        return site;
    }
    void recover(Proposed p,Map<Integer,ExecutableElement> returns) {
        var factory=returns.get(input(p.receiver(),"return"));
        if(factory==null || !factory.getModifiers().contains(Modifier.STATIC))return;
        if(factory.getReturnType().getKind()!=TypeKind.DECLARED ||
            !(types.asElement(factory.getReturnType()) instanceof TypeElement owner))return;
        int n=p.actuals().size();
        ExecutableElement only=null;
        for(var member:elements.getAllMembers(owner)) {
            if(!(member instanceof ExecutableElement method) || member.getKind()!=ElementKind.METHOD ||
                !member.getSimpleName().contentEquals(p.name()))continue;
            int width=method.getParameters().size();
            if(method.isVarArgs() && n>=width-1)return;
            if(width!=n)continue;
            if(only!=null)return;
            only=method;
        }
        if(only==null || only.isVarArgs() || !only.getModifiers().contains(Modifier.PUBLIC)
             || only.getModifiers().contains(Modifier.STATIC) || !methodElements.containsKey(only)
             || !collection(only.getReturnType()))return;
        for(int i=0;i<n;i++) {
            var a=p.actuals().get(i);
            var expected=only.getParameters().get(i).asType();
            if(a==null || (a.getKind()!=TypeKind.ERROR && expected.getKind()!=TypeKind.ERROR
                && !types.isAssignable(a,expected)))return;
        }
        var src=symbols.get(only);
        if(src==null || src<=0)return;
        link(virtual,src,p.site(),"return");
        Node a=nodes.get(src),b=nodes.get(p.site());
        outStream.println("LINK\tfactory\t"+src+"\t"+a.owner()+"\t"+a.line()+
            "\t"+p.site()+"\t"+b.owner()+"\t"+b.line());
    }
    void connectOverrides() {
        var returns=new HashMap<Integer,ExecutableElement>();
        for(var e:methodElements.keySet()) {
            if(e instanceof ExecutableElement m && symbols.containsKey(e))
                returns.put(symbols.get(e),m);
        }
        for(var p:proposals)recover(p,returns);
        super.connectOverrides();
    }
}
