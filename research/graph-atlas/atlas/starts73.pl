use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Choose63 qw(hit);
use List::Util qw(max);

my $d=index_by('results/chooser63.csv','issue');
my @waves=qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth twentyfirst);
my @keys=qw(n lines distinct methodKeys logOnly frameOnly both neither noLogMethods noFrameMethods
   partialLog partialFrame noMethod noData matchedWithoutData coordinateOnly exactWithoutData broadWithoutData
   restoredBoth restoredWithMethod restoredWithoutMethod stillBlank hits noDataHits noDataMiss restoredMiss);
my (%total,%seen,%projects);
for my $w (@waves) {
    my $name=$w eq 'ninth' ? 'project' : $w;
    my %o=map {$_->{issue}=>$_} grep {$_->{dataset} eq $w} rows("results/$name-observations.csv");
    my $pairs=index_by("results/$w-pairs.csv",'issue');
    if ($w eq 'nineteenth') {
        for my $r (rows('results/nineteenth-legacy-observations.csv')) {
            die 'legacy' if $o{$r->{issue}};
            $o{$r->{issue}}=$r;
        }
        for my $r (rows('results/nineteenth-legacy-pairs.csv')) {
            die 'pairs' if $pairs->{$r->{issue}};
            $pairs->{$r->{issue}}=$r;
        }
    }
    my %eval;
    if ($w eq 'twentieth' || $w eq 'twentyfirst') {
        %eval=%{index_by("whole/results/$w/evaluation/cases.csv",'issue')};
    }
    for my $a (rows("whole/results/$w/graphs.csv")) {
        next unless $a->{view} eq 'all';
        my $k=$a->{issue};
        die "seen $k" if $seen{$k}++;
        my $l=delete $o{$k} or die "observations $k";
        my $p=delete $pairs->{$k} or die "pair $k";
        die "inputs $k" unless $p->{repo} eq $a->{repo} && $p->{repo} eq $l->{repo} && $p->{parent} eq $a->{parent}
            && $p->{logs}==$l->{lines} && $l->{lines}>=$l->{distinct_lines} && $l->{distinct_lines}>0;
        my ($log,$stack,$call,$data,$exact,$broad)=@$a{qw(anchors stack extra_deep_bothcall_roots
             extra_deep_receiver_roots extra_raw_exact_roots extra_raw_methods_roots)};
        die "method $k" if $a->{logMethods}>$log || $a->{frameMethods}>$stack ||
            (!$call)!=(!($log || $stack)) || (!$call)!=(!($a->{logMethods} || $a->{frameMethods}));
        die "roots $k" unless $data>=max($a->{logs},$a->{frameCalls}) && $data<=$a->{logs}+$a->{frameCalls}
            && (!$data || $call) && (!$exact || $a->{logs} || $a->{extra_rawLines})
            && (!$broad || $a->{logs} || $a->{extra_rawCalls});
        my @groups=('all',$w);
        my $hit;
        if (my $r=delete $d->{$k}) {
            die "ranking $k" unless $r->{repo} eq $a->{repo} && $r->{wave} eq $w;
            my $cohort=$r->{cohort};
            push @groups,$cohort;
            if ($r->{difficult}) {
                push @groups,$cohort.'Hard';
                push @groups,$cohort.'HardSeparate' if $r->{separate};
            }
            $hit=hit($r->{distant});
            if ($cohort eq 'later') {
                my $c=delete $eval{$k} or die "missing $k";
                die "paired $k" unless $c->{repo} eq $r->{repo} && $c->{gold}==$r->{labels}
                    && $c->{distant}==$r->{distant} && $c->{panel}==$r->{difficult}
                    && $c->{no_call_root}==!$call && $hit==$c->{distant_hit};
                my $far=$c->{deep_bothcall}>=3 || $c->{deep_bothcall}<0;
                my $selected=$c->{audited} && $c->{clean} && $c->{gold} && !$c->{frame_gold} && !$c->{zero_root} && $far;
                die "lost strict $k" if $c->{panel} && !$selected;
                if ($selected) {
                    die "unmapped $k" if $c->{mapped}!=$c->{gold} || $c->{missing_declaration};
                    push @groups,'laterWider',$c->{panel} ? 'laterPanel' : $call ? 'laterOtherStart' : 'laterUnanchored';
                }
            }
        }
        my %v=(n=>1,lines=>$l->{lines},distinct=>$l->{distinct_lines},methodKeys=>$log+$stack,
            logOnly=>$log && !$stack,frameOnly=>$stack && !$log,both=>$log && $stack>0,neither=>!$log && !$stack,
            noLogMethods=>!$a->{logMethods},noFrameMethods=>!$a->{frameMethods},
            partialLog=>$log>$a->{logMethods},partialFrame=>$stack>$a->{frameMethods},
            noMethod=>!$call,noData=>!$data,matchedWithoutData=>$call && !$data,
            coordinateOnly=>!$call && $a->{extra_observed}>0,
            exactWithoutData=>!$data && $exact>0,broadWithoutData=>!$data && $broad>0,
            restoredBoth=>!$data && $exact && $broad>0,restoredWithMethod=>!$data && $call && ($exact||$broad)>0,
            restoredWithoutMethod=>!$call && ($exact||$broad)>0,stillBlank=>!$data && !$exact && !$broad);
        die 'key count' unless keys(%v)==@keys-4;
        for my $g (@groups) {
            $projects{$g}{$a->{repo}}=1;
            my $r=$total{$g}//={};
            $r->{$_}+=$v{$_} for keys %v;
            if ($g=~/^(earlier|later)/) {
                die 'rank' unless defined $hit;
                $r->{hits}+=$hit;
                $r->{noDataHits}+=!$data && $hit;
                $r->{noDataMiss}+=!$data && !$hit;
                $r->{restoredMiss}+=!$data && !$hit && ($exact||$broad)>0;
            }
        }
    }
    die "extras $w" if keys(%o) || keys(%$pairs) || keys(%eval);
}
die 'coverage' unless keys(%seen)==1964 && !keys %$d;
print join(',', 'group','projects',@keys),"\n";
for my $g ('all',@waves,sort grep {/^(earlier|later)/} keys %total) {
    my $r=$total{$g};
    die 'sum' unless $r->{logOnly}+$r->{frameOnly}+$r->{both}+$r->{neither}==$r->{n}
        && $r->{matchedWithoutData}+$r->{noMethod}==$r->{noData}
        && $r->{noData}==$r->{restoredWithMethod}+$r->{restoredWithoutMethod}+$r->{stillBlank}
        && $r->{noData}==$r->{exactWithoutData}+$r->{broadWithoutData}-$r->{restoredBoth}+$r->{stillBlank};
    print join(',', $g,scalar keys %{$projects{$g}},map {$r->{$_}//''} @keys),"\n";
}
