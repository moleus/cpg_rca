package org.apache.flink.runtime.checkpoint;

import java.util.*;

public class CountProbe {
    static void attempt(int started, String terminal, boolean separate) {
        var a = new CheckpointStatsCounts();
        var b = separate ? new CheckpointStatsCounts() : a;
        for (int i = 0; i < started; i++) a.incrementInProgressCheckpoints();
        var trace = new StringJoiner("/");
        trace.add("" + a.getNumberOfInProgressCheckpoints());
        int caught = 0;
        for (char op : terminal.toCharArray()) {
            try {
                if (op == 'C') a.incrementCompletedCheckpoints();
                else a.incrementFailedCheckpoints();
            } catch (IllegalStateException expected) {
                caught++;
            }
            trace.add("" + a.getNumberOfInProgressCheckpoints());
        }
        String status = "ok";
        var frames = new StringJoiner("/");
        try {
            var snap = b.createSnapshot();
            if (snap.getNumberOfInProgressCheckpoints() != b.getNumberOfInProgressCheckpoints())
                throw new AssertionError();
        } catch (IllegalArgumentException ex) {
            status = ex.getMessage();
            for (var f : ex.getStackTrace()) {
                if (f.getClassName().equals(CountProbe.class.getName())) break;
                frames.add(f.getMethodName() + "@" + f.getLineNumber());
            }
        }
        System.out.println(started + "\t" + terminal + "\t" + separate + "\t" + trace + "\t" + caught
            + "\t" + a.getNumberOfCompletedCheckpoints() + "\t" + a.getNumberOfFailedCheckpoints()
            + "\t" + b.getNumberOfInProgressCheckpoints() + "\t" + status + "\t" + frames);
    }

    public static void main(String[] args) {
        for (int n = 0; n < 3; n++)
            for (int i = 1; i < 16; i++)
                for (boolean separate : new boolean[]{false,true})
                    attempt(n,Integer.toBinaryString(i).substring(1).replace('1','C').replace('0','F'),separate);
    }
}
