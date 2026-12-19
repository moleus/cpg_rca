import java.nio.ByteBuffer;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Random;
import com.sun.management.ThreadMXBean;

public final class Meter {
    static final ThreadMXBean bean = (ThreadMXBean) ManagementFactory.getThreadMXBean();
    static final byte[] a = new byte[32769], b = new byte[32769], invalid = new byte[32767];
    static final byte[] octet = {(byte)255};
    static volatile int sink;
    static final String[] subjects = {"HBASE-13329", "CASSANDRA-2165", "HDDS-8920", "NIFI-9727"};

    static int invoke(int kind, boolean target) throws Exception {
        switch (kind) {
            case 0:
                try {
                    oldraw.HFileWriterImpl.probe(target ? a : invalid, 0, 32769, b, 0, 32769);
                    throw new AssertionError();
                } catch (ArrayIndexOutOfBoundsException error) {return -1;}
            case 1:
                return oldraw.ByteBufferUtil.inputStream(ByteBuffer.wrap(octet,0,target ? 1 : 0)).read();
            case 2:
                return oldraw.HddsClientUtils.probe(target ? '\uff5a' : 'z',true) ? 1 : 0;
            case 3:
                return oldraw.CorrelationAttributePartitioner.probe(3819455,target ? 93 : 94);
            default: throw new AssertionError();
        }
    }

    record Batch(int frequency,int label,int offset){}
    static String timed(int kind, Batch trial) throws Exception {
        int n = kind==0 ? 100 : 10000;
        boolean[] target = new boolean[n];
        if (trial.label==1) {
            for(int i=0;i<n;i++)target[i]=(i+trial.offset)%100<trial.frequency;
        }
        long cpu = bean.getCurrentThreadCpuTime();
        long bytes = bean.getCurrentThreadAllocatedBytes();
        int sum=0;
        for(int i=0;i<n;i++)sum+=invoke(kind,target[i]);
        sink=sum;
        long allocated = bean.getCurrentThreadAllocatedBytes()-bytes;
        long elapsed = bean.getCurrentThreadCpuTime()-cpu;
        if(sum != n*(kind==3 ? 93 : kind==2 ? 1 : -1))throw new AssertionError();
        return subjects[kind]+","+trial.frequency+","+trial.label+","+n+","+elapsed+","+allocated;
    }

    public static void main(String[] args) throws Exception {
        b[32768]=2;
        if(!bean.isThreadAllocatedMemoryEnabled() || !bean.isCurrentThreadCpuTimeSupported())throw new AssertionError();
        Random rng = new Random(20261219L + Integer.parseInt(args[0]));
        for(int k=0;k<4;k++){
            for(int i=0;i<36;i++)timed(k,new Batch(100,i%2,i));
            var jobs = new ArrayList<Batch>();
            for(int freq:new int[]{0,1,100})
                for(int label=0;label<2;label++)
                    for(int i=0;i<20;i++)jobs.add(new Batch(freq,label,rng.nextInt(100)));
            Collections.shuffle(jobs,rng);
            for(Batch j:jobs)System.out.println(timed(k,j));
        }
    }
}
