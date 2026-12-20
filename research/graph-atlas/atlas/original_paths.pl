use strict;
use warnings;
use JSON::PP qw(decode_json);
use List::Util qw(min sum0);

my $dir='whole/results/original';
my @walks=qw(values receiver wide log exact calls backcall bothcall deep_values deep_receiver deep_bothcall);
my (%pairs,%manifest,%hypothesis,%cause,%top,%roots,%labels,%graphs,%targets);
sub table {
    my ($path,$use)=@_;
    open my $h,'<',$path or die "$path $!";
    chomp(my $header=<$h>);
    my @cols=split /,/,$header;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "$path line $." unless @cols==@v && !/"/;
        my %r;
        @r{@cols}=@v;
        $use->($r{issue},\%r);
    }
}
sub keyed {
    my ($path,$rows)=@_;
    table($path,sub {
        my ($k,$r)=@_;
        die "$path duplicate $k" if exists $rows->{$k};
        $rows->{$k}=$r;
    });
}
keyed('results/original-pairs.csv',\%pairs);
keyed('mechanisms.csv',\%hypothesis);
keyed('original-reviews.csv',\%cause);
keyed("$dir/census.csv",\%manifest);
die 'pair count' unless keys(%pairs)==271 && keys(%manifest)==271 && keys(%cause)==60;
open my $prior,'<','results/producer-study.csv' or die $!;
die unless <$prior>=~/,producers_top,split_top$/;
while (<$prior>) {
    my ($k,$tail)=(split /,/,$_,19)[0,18];
    next unless exists $pairs{$k};
    die "producer $k" if exists $top{$k} || $tail!~/^"?(\[.*?\])"?,/;
    my $v=decode_json($1=~s/""/"/gr);
    die $k if @$v>10;
    $top{$k}={map {$_=>1} @$v};
}
for my $repo (qw(flink zookeeper)) {
    keyed("$dir/$repo-cases.csv",\%graphs);
    open my $links,'<',"results/$repo-links.jsonl" or die $!;
    while (<$links>) {
        my $r=decode_json($_);
        my $k=$r->{issue};
        die "roots $k" if exists $roots{$k} || !$graphs{$k};
        my @a=grep {defined} @{$r->{anchors}}[0..5];
        my @s=grep {defined} @{$r->{stack}}[0..9];
        $roots{$k}={map {$_=>1} @a,@s};
        die "root lengths $k" unless @a==$graphs{$k}{anchors} && @s==$graphs{$k}{stack};
    }
    open my $incidents,'<',"results/$repo.jsonl" or die $!;
    while (<$incidents>) {
        my $r=decode_json($_);
        my $k=$r->{issue};
        next unless exists $pairs{$k};
        for my $g (@{$r->{gold}}) {
            my ($p,$lo,$hi,$name)=@$g;
            die "$k label" if $labels{$k}{"$p:$lo-$hi $name"}++;
        }
    }
    table("$dir/$repo-targets.csv",sub {
        my ($k,$r)=@_;
        my $m=$r->{method};
        die "$k $m" unless exists $graphs{$k} && $labels{$k}{$m} && !exists $targets{$k}{$m};
        die "$k $m inputs" unless $top{$k} && $roots{$k} && $r->{prior}==($top{$k}{$m} // 0)
            && $r->{off_root}==1-($roots{$k}{$m} // 0);
        die "$k $m span" unless $r->{matches}==1 && $r->{expr}>=0 && $r->{in_tree}==1
            && $r->{role}>=0 && ($r->{role}==0)==$r->{off_root};
        for my $w (@walks) {
            die "$k $m $w" unless $r->{$w}=~/^(?:-1|[0-9]+)$/;
            die "$k $m boundary $w" if $w=~/^deep_(.+)/ && $r->{$1}!=($r->{$w}<=24 ? $r->{$w} : -1);
        }
        $targets{$k}{$m}=$r;
    });
}
die 'incomplete replay' unless keys(%graphs)==271 && keys(%targets)==271;
my @cols=qw(issues off_cases no_seed gold off_root off_expr prior root_only reached reached_labels reached_prior retained_prior overlap newly_reachable optimistic_union worst_top10 best_top10 tie_cutoff outscored missed_behind_10 missed_behind_100 missed_behind_1000 missed_behind_10000);
my (%summary,@rows);
for my $k (sort keys %pairs) {
    my ($p,$g,$c)=($pairs{$k},$graphs{$k},$manifest{$k});
    for my $field (keys %$p) {die "$k $field" unless $p->{$field} eq $g->{$field}}
    die "$k manifest" unless $g->{parent} eq $c->{parent} && $g->{repo} eq $c->{repo}
        && !$c->{nonregular_java} && $g->{parsed}==$c->{regular_java}
        && $g->{sourceInvocations}==sum0(@$g{qw(siteSource siteOther siteUncertain unvisitedSites)});
    my @all=values %{$targets{$k}};
    my @off=grep {$_->{off_root}} @all;
    my $prior=grep {$_->{prior}} @off;
    my $expr=grep {$_->{expr}>0} @off;
    my $has=0+!!$prior;
    my $none=0+!keys(%{$roots{$k}});
    die "$k labels" unless @all==$p->{gold} && @all==keys(%{$labels{$k}}) && @all==$g->{unique}
        && @all==$g->{in_tree} && (grep {$_->{expr}>0} @all)==$g->{with_expr}
        && @off==$p->{off_root} && @off==$g->{off_mapped} && $prior==$g->{prior_off};
    die "$k review" unless $hypothesis{$k} && (exists $cause{$k})==$p->{strict};
    my $tag=$hypothesis{$k}{hypothesis};
    my $manual=$p->{strict} ? $cause{$k}{mechanism} : '';
    my @groups=('all',$p->{repo},"tag.$tag");
    push @groups,'eligible' if @off;
    push @groups,'seeded' if @off && !$none;
    push @groups,'strict',"review.$manual" if $p->{strict};
    my $first=!@off ? 'root_only' : $none ? 'no_seed' : 'no_link';
    for my $name (qw(values receiver deep_receiver exact deep_bothcall)) {
        next unless $first eq 'no_link';
        $first=$name if $g->{$name.'_targets'};
    }
    my @row=($k,$p->{repo},$p->{strict},$tag,$manual,$first,scalar @all,scalar @off,$expr,$has);
    for my $w (@walks) {
        my @hit=grep {$_->{$w}>0} @off;
        my $best=@hit ? min(map {$_->{$w}} @hit) : -1;
        my $overlap=grep {$_->{prior}} @hit;
        my ($pool,$before,$through)=map {$g->{$w.'_'.$_}} qw(pool before through);
        die "$k $w" unless $best==$g->{$w.'_best'} && @hit==$g->{$w.'_targets'} && $overlap==$g->{$w.'_prior'}
            && @hit<=$pool && $pool<=$g->{pool} && $before>=0 && $through<=$pool
            && (@hit ? $through>$before && (grep {$_->{$w}==$best} @hit)<=$through-$before : !$through && !$before);
        my $reach=0+!!@hit;
        my $sure=0+($reach && $through<=10);
        my $possible=0+($reach && $before<10);
        push @row,$best,$before,$through,$overlap;
        my @v=(1,0+!!@off,$none,scalar @all,scalar @off,$expr,$has,0+!@off,$reach,scalar @hit,
            $overlap,0+!!$overlap,0+($has && $reach),0+($reach && !$has),0+($has || $reach),
            $sure,$possible,$possible-$sure,$reach-$possible,
            map {0+(!$has && $reach && $before>=$_)} 10,100,1000,10000);
        die 'fields' unless @v==@cols;
        for my $group (@groups) {
            $summary{$group}{$w}[$_]+=$v[$_] for 0..$#v;
        }
    }
    push @rows,\@row;
}
die "population" unless join(',',@{$summary{all}{values}}[0..7]) eq '271,235,74,972,890,886,41,36'
    && join(',',@{$summary{strict}{values}}[0..7]) eq '60,60,0,246,246,245,17,0';
if (@ARGV==1 && $ARGV[0] eq '--cases') {
    print join(',',qw(issue repo strict hypothesis review first_route gold off_root off_expr prior),
        map {my $w=$_;map {$w.'_'.$_} qw(best before through prior)} @walks),"\n";
    print join(',',@$_),"\n" for @rows;
} else {
    die "expected --cases or no arguments" if @ARGV;
    print join(',',qw(group mode),@cols),"\n";
    for my $group (sort keys %summary) {
        print join(',',$group,$_,@{$summary{$group}{$_}}),"\n" for @walks;
    }
}
