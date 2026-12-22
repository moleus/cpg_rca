use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
my $d='whole/results/nineteenth';
my $obs=index_by("$d/evidence/observations.csv",'issue');
my $cases=index_by("$d/evaluation/cases.csv",'issue');
my $source=index_by("$d/graphs.csv",qw(issue view));
my $table=index_by('whole/results/literal-sites/cases.csv',qw(issue paired));
my (%projects,%next,%counts);
for my $k (sort keys %$cases) {
    push @{$projects{$cases->{$k}{repo}}},$k;
}
for my $group (values %projects) {
    next if @$group==1;
    $next{$group->[$_]}=$group->[($_+1)%@$group] for 0..$#$group;
}
die "inputs" unless keys(%$table)==138 && keys(%next)==68;
for my $k (sort keys %$cases) {
    my $c=$cases->{$k};
    my $g=$source->{"$k/all"};
    my $o=$obs->{$k};
    my $r=delete $table->{"$k/1"};
    my $f=delete $table->{"$k/0"};
    die "graph $k" unless $r->{observation} eq $k && $r->{files}==$g->{parsed}
        && $r->{methods}==$g->{methods} && $r->{errors}==$g->{syntax} && $r->{logged}==$o->{logger};
    if (exists $next{$k}) {
        die "reference $k" unless $f && $f->{observation} eq $next{$k};
        die "rotation $k" if grep {$r->{$_} ne $f->{$_}} qw(files methods errors literals syntax_digest logged);
    } else {
        die "singleton $k" if $f;
    }
    my @groups=('all',$c->{family});
    if ($c->{family} eq 'separate') {
        push @groups,'primary' if $c->{primary};
        if (!$r->{logged} && $c->{gold}) {
            push @groups,'missing',$o->{stack}?'stack':'neither';
        }
    }
    for my $mode (qw(logger direct wrapper exception)) {
        for my $t (grep {defined} ($r,$f)) {
            my $p=$obs->{$t->{observation}};
            die "$k signals" unless $t->{logs}==$p->{lines} && $t->{headers}==$p->{headers};
            my ($unique,$old,$extra,$events,$sites,$hash)=map {$t->{$mode."_".$_}} qw(unique old extra events methods digest);
            die "$k units" unless $unique==$old+$extra && $unique<=$sites && $unique<=$events
                && $hash=~/^[0-9a-f]{64}$/ && $old<=$t->{logged};
        }
        for my $group (@groups) {
            my $x=($counts{$group}{$mode}//={});
            my $a=$r->{$mode.'_unique'}>0;
            $x->{n}++;
            $x->{positive}+=!!$a;
            $x->{extra}+=($r->{$mode.'_extra'}>0);
            next unless $f;
            my $b=$f->{$mode.'_unique'}>0;
            $x->{paired}++;
            $x->{true}+=!!$a;
            $x->{rotated}+=!!$b;
            $x->{both}+=($a && $b);
            $x->{same_set}+=($a && $b && $r->{$mode.'_digest'} eq $f->{$mode.'_digest'});
            $x->{true_only}+=($a && !$b);
            $x->{rotated_only}+=(!$a && $b);
        }
    }
}
die "left" if keys %$table;
my @names=qw(n positive extra paired true rotated both same_set true_only rotated_only);
print join(',',qw(group mode),@names),"\n";
for my $g (sort keys %counts) {
    for my $mode (sort keys %{$counts{$g}}) {
        print join(',',$g,$mode,(map {$counts{$g}{$mode}{$_}//0} @names)),"\n";
    }
}
