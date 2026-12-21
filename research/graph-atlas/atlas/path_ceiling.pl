use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(max);

my $path='whole/results';
my $check=index_by("$path/end-aliases/coverage.csv",qw(wave group));
my @modes=qw(values receiver deep_values deep_receiver);
my @base=qw(parsed declarations unmatched pool retrieved gold target_file declared_targets target_expr mapped hard_pool hard_targets);
my @cols=('reports',@base,qw(hard_reach hard_hits hits),
    (map {($_.'_targets',$_.'_reach',$_.'_hit',$_.'_ceiling')} @modes),
    qw(no_deep_miss need min_extra));
my (%s,%seen);
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth)) {
    my $name=$w eq 'fourteenth'?'development':$w eq 'fifteenth'?'cases':undef;
    my $f=defined $name ? index_by("$path/transfer/$name.csv",'issue') : {};
    for my $r (rows("$path/$w/all-audit.csv")) {
        my $k=$r->{issue};
        die "invalid $k" if $seen{$k}++ || !$r->{built} || $r->{pool}!=$r->{declarations}+$r->{unmatched}
            || $r->{gold}!=$r->{mapped} || $r->{declared_targets}<$r->{target_expr}
            || $r->{target_file}<$r->{declared_targets} || $r->{gold}<$r->{target_file}
            || $r->{hard_targets}>$r->{receiver_targets}
            || !!$r->{hard}!=!!$r->{hard_targets} || $r->{hard}>$r->{hard_pool};
        for my $pair ('values receiver','deep_values deep_receiver','values deep_values','receiver deep_receiver','deep_receiver target') {
            my ($a,$b)=split ' ',$pair;
            die "$k $pair" if $r->{$a.'_targets'}>$r->{$b eq 'target'?'target_expr':$b.'_targets'};
        }
        my @groups=('all');
        my %scores=(initialized=>$r->{initialized});
        if ($r->{primary}) {
            push @groups,'primary';
            push @groups,'outside' if $r->{outside};
            push @groups,'unique' if $r->{unique};
            if (defined $name) {
                my $p=delete $f->{$k};
                die "fusion $k" if !$p || grep {$p->{$_} ne $r->{$_}} qw(pool initialized mapped repo);
                $scores{fusion}=$p->{fusion};
            }
        }
        for my $base (keys %scores) {
            my $rank=$scores{$base};
            die "$k $base" if $rank>$r->{pool} || !!$rank!=!!$r->{mapped};
            my $hit=0+($rank>0 && $rank<=10);
            for my $wave ($w,'pooled') {
                for my $g (@groups) {
                    next if $base eq 'fusion' && $g eq 'all';
                    my $o=$s{"$wave,$g,$base"}//={};
                    ++$o->{reports};
                    $o->{$_}+=$r->{$_} for @base;
                    $o->{hard_reach}+=($r->{hard_targets}>0);
                    $o->{hard_hits}+=($r->{hard}>0 && $r->{hard}<=10);
                    $o->{hits}+=$hit;
                    for my $m (@modes) {
                        my $t=$r->{$m.'_targets'};
                        $o->{$m.'_targets'}+=$t;
                        $o->{$m.'_reach'}+=($t>0);
                        $o->{$m.'_hit'}+=($hit && $t>0);
                        $o->{$m.'_ceiling'}+=($hit || $t>0);
                    }
                    $o->{no_deep_miss}+=(!$hit && !$r->{deep_receiver_targets});
                }
            }
        }
    }
    die "extra ranks $w" if keys %$f;
}
print join(',',qw(wave group base),@cols),"\n";
for my $key (sort keys %s) {
    my ($w,$group,$base)=split ',',$key;
    my $o=$s{$key};
    my $n=$o->{reports};
    my $cap=$o->{deep_receiver_ceiling};
    die $key unless $o->{no_deep_miss}+$cap==$n;
    for my $m (@modes) {
        die "$key $m" unless $o->{$m.'_ceiling'}==$o->{hits}+$o->{$m.'_reach'}-$o->{$m.'_hit'};
    }
    if ($base eq 'initialized' && $group =~ /^(all|primary)$/) {
        my $c=delete $check->{"$w/$group"} or die $key;
        die "reference $key" if grep {$o->{$_}!=$c->{$_}} qw(reports unmatched pool gold mapped declared_targets target_expr);
        for my $m (@modes) {
            die "reach $key" if $o->{$m.'_targets'}!=$c->{$m.'_targets'} ||
                $o->{$m.'_reach'}!=$c->{$m.'_targets_reports'};
        }
    }
    $o->{need}=int((4*$n+4)/5);
    $o->{min_extra}=max(0,$o->{need}-$cap);
    print join(',',$key,@$o{@cols}),"\n";
}
die "reference rows" if keys %$check;
