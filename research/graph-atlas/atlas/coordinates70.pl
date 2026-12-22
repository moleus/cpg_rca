use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Choose63 qw(hit);
use List::Util qw(min);
my @waves=qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth twentyfirst);
my $d=index_by('results/chooser63.csv','issue');
my $z=index_by('results/directions67.csv','issue');
my @metrics=qw(reports files methods seen resolved expression complete noExpression noResolution absentOnly
    coordinates absent ambiguous unique matched expressionNodes methodsWithCoordinates additionalMethods
    cappedLogs cappedStack allLogMethods allFrameMethods logCalls frameCalls
    linePlusLogs broaderPlusLogs);
my (%part,%seen,%ceiling);
my @gain=qw(n base newCoordinates newDeclarations newLines coordinates declarations lines need);
for my $w (@waves) {
    my $c=index_by("results/$w-census.csv",'issue');
    if ($w eq 'nineteenth') {
        for my $r (rows("results/nineteenth-legacy-census.csv")) {
            die 'legacy overlap' if exists $c->{$r->{issue}};
            $c->{$r->{issue}}=$r;
        }
    }
    my $g=index_by("whole/results/$w/graphs.csv",qw(issue view));
    for my $k (sort keys %$c) {
        die 'key' if $seen{$k}++;
        my $a=delete $g->{"$k/all"} or die $k;
        my $p=delete $g->{"$k/prior"} or die $k;
        my $r=$c->{$k};
        die "paired $k" if grep {$a->{$_} ne $p->{$_}} qw(repo parent manifest parsed methods tree);
        die "source $k" unless $a->{manifest} eq $r->{java_manifest_sha256} && $a->{parsed}==$r->{regular_java}
            && $a->{parent} eq $r->{parent} && $a->{tree} eq $r->{tree} && $a->{repo} eq $r->{repo};
        die "cap $k" unless $p->{anchors}==min(6,$a->{anchors}) && $p->{stack}==min(10,$a->{stack})
            && !$p->{lines} && !$p->{extra_observed};
        my ($n,$b,$x,$u,$m,$e,$o,$more)=@$a{qw(extra_observed extra_absent extra_ambiguous extra_unique
            extra_matchedLines extra_rawLines extra_matchedMethods extra_additionalMethods)};
        die "match $k" unless $n==$b+$x+$u && $n<=$a->{lines} && $u>=$m && $m<=$e &&
            $o<=$u && $more<=$o && !!$m==!!$e && !!$o==!!$u;
        my %flags=(reports=>1,files=>$a->{parsed},methods=>$a->{methods},seen=>0+($n>0),
            resolved=>0+($u>0),expression=>0+($m>0),complete=>int($n>0 && $m==$n),
            noExpression=>int($u>0 && !$m),noResolution=>int($n>0 && !$u),absentOnly=>int($n>0 && $b==$n),
            coordinates=>$n,absent=>$b,ambiguous=>$x,unique=>$u,matched=>$m,expressionNodes=>$e,
            methodsWithCoordinates=>$o,additionalMethods=>$more,cappedLogs=>0+($a->{anchors}>6),
            cappedStack=>0+($a->{stack}>10),allLogMethods=>$a->{logMethods},allFrameMethods=>$a->{frameMethods},
            logCalls=>$a->{logs},frameCalls=>$a->{frameCalls},linePlusLogs=>$a->{extra_raw_exact_roots},
            broaderPlusLogs=>$a->{extra_raw_methods_roots});
        my @groups=('all',$w);
        if (my $t=delete $d->{$k}) {
            die "ranking $k" unless $t->{wave} eq $w && $t->{repo} eq $r->{repo};
            push @groups,'ranked';
            if ($t->{difficult}) {
                my $name=$t->{cohort} eq 'earlier' ? 'hard' : 'recentHard';
                push @groups,$name;
                push @groups,$name.'Separate' if $t->{separate};
                for my $cohort ($name,($t->{separate} ? ($name.'Separate') : ())) {
                    my $b=$ceiling{$cohort}//={map {$_=>0} @gain};
                    my $hit=hit($t->{distant});
                    $b->{n}++;
                    $b->{base}++ if $hit;
                    $b->{newCoordinates}++ if !$hit && $n;
                    $b->{newDeclarations}++ if !$hit && $u;
                    $b->{newLines}++ if !$hit && $m;
                    $b->{coordinates}++ if $hit || $n;
                    $b->{declarations}++ if $hit || $u;
                    $b->{lines}++ if $hit || $m;
                }
                push @groups,$name.'Miss' unless hit($t->{distant});
                if ($name eq 'hard') {
                    my $x=delete $z->{$k} or die $k;
                    push @groups,'anyMiss' unless $x->{any10};
                    push @groups,'callOnly' if $x->{callOnly};
                    push @groups,'callOnlySeparate' if $x->{callOnly} && $x->{separate};
                }
            }
        }
        for my $group (@groups) {
            $part{$group}{$_}+=$flags{$_} for @metrics;
        }
    }
    die "outside census $w" if keys %$g;
}
die 'coverage' if keys %$d || keys %$z;
if (@ARGV==1 && $ARGV[0] eq 'bounds') {
    print join(',','group',@gain),"\n";
    for my $cohort (sort keys %ceiling) {
        my $b=$ceiling{$cohort};
        $b->{need}=int((4*$b->{n}+4)/5);
        print join(',',$cohort,@$b{@gain}),"\n";
    }
    exit;
}
die 'unknown arguments' if @ARGV;
print join(',', 'group',@metrics),"\n";
for my $group (sort keys %part) {
    print join(',',$group,@{$part{$group}}{@metrics}),"\n";
}
