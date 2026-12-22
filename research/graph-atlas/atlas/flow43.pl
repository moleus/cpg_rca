use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum0);

my @nodes=qw(local parameter instance static);
my @edges=qw(use load store argument return receiver unresolvedReceiver);
my @metrics=(qw(edits reached missing unmapped),@nodes,@edges,qw(field bridge fieldOnly noField localOrParam
    localOrParamOnly noUseOrField control oneStep crossEdge extendedRoots extendedReceiver));
my %sizes=(thirteenth=>91,fourteenth=>466,fifteenth=>91,sixteenth=>27,seventeenth=>81,
    eighteenth=>35,nineteenth=>70,twentieth=>39,twentyfirst=>178,twentysecond=>10);

sub points {
    my ($p,$seq)=@_;
    my @path=split / \| /,$p->{points};
    die 'points' if @path!=(@$seq ? @$seq+1 : 0);
    my (@kind,@name,%seen,%count,%edges);
    for my $point(@path) {
        my ($id,$type,$name)=$point=~m{^(\d+)\@.+:-?\d+/([^/]+)/([^/]*)$};
        die 'node identity' unless $id && !$seen{$id}++;
        push @kind,$type;
        push @name,$name;
        $count{$type}++;
    }
    for my $k (@nodes) {
        die 'node type' unless $p->{$k}==($count{$k}//0);
    }
    for my $i(0..$#$seq) {
        my $op=$seq->[$i];
        next unless $op=~/^(load|store|use|argument|return)$/;
        my $link=join(',',$op,@kind[$i,$i+1]);
        die "shape $link" unless $link=~/^(?:load,(?:instance|static),read|store,write,(?:static|instance)|use,(?:local|parameter|write),read|argument,[^,]+,parameter|return,result,call)$/;
        die 'name mismatch' unless $op eq 'argument' || $name[$i] eq $name[$i+1];
        $edges{$link}++;
    }
    return \%edges;
}

sub classify {
    my ($p)=@_;
    my $d=$p->{steps};
    die 'distance' unless $d eq '-1' || ($d=~/^[1-9]\d*$/ && $d<=24);
    my @seq=split / /,$p->{transfers};
    my %edge;
    ++$edge{$_} for @seq;
    die 'length' unless @seq==($d<0?0:$d);
    my %v=(edits=>1,reached=>int($d>0),missing=>int($d<0));
    for my $k (@nodes,@edges) {
        die "invalid $k" unless $p->{$k}=~/^\d+$/ && ($d>0 || !$p->{$k});
        $v{$k}=int($p->{$k}>0);
    }
    for my $k (@edges) {
        die "transfers $k" unless $p->{$k}==($edge{$k}//0);
    }
    die 'values mode' if $p->{mode} eq 'values' && ($v{receiver} || $v{unresolvedReceiver});
    my $pairs=grep {$seq[$_] eq 'store' && $seq[$_+1] eq 'load'} 0..$#seq-1;
    die 'bridge' unless $pairs==$p->{instance}+$p->{static} && $pairs==$p->{load} && $pairs==$p->{store};
    $v{field}=int($v{instance}||$v{static});
    $v{bridge}=int($pairs>0);
    $v{localOrParam}=int($v{local}||$v{parameter});
    $v{fieldOnly}=int($v{field} && !$v{localOrParam});
    $v{noField}=int($d>0 && !$v{field});
    $v{localOrParamOnly}=int(!$v{field} && $v{localOrParam});
    $v{noUseOrField}=int($d>0 && !$v{use} && !$v{field});
    $v{control}=int(!!($edge{condition} || $edge{control}));
    $v{oneStep}=int($d==1);
    $v{crossEdge}=int($v{field} || $v{argument} || $v{return});
    return \%v;
}

sub inspect_wave {
    my ($wave,$edges)=@_;
    my $base="whole/results/$wave";
    my $numeric=$wave eq 'twentyfirst' || $wave eq 'twentysecond';
    my $recent=$numeric || $wave eq 'nineteenth' || $wave eq 'twentieth';
    my $historic=$wave=~/^(thirteenth|fourteenth|fifteenth|sixteenth)$/;
    my $cases=index_by($recent ? "$base/evaluation/cases.csv" : "$base/all-audit.csv","issue");
    die 'size' unless keys(%$cases)==$sizes{$wave};
    my (%items,%dist,%audit,%result);
    my %hard=map {$_->{issue}=>$_->{difficult}} grep {$_->{wave} eq $wave}
        rows($historic ? 'results/writer-opportunities.csv' : 'results/panel-routes.csv');
    my %targets;
    if (!$recent || $wave eq 'nineteenth') {
        for my $t (rows("$base/targets.tsv.gz")) {
            die 'target' if !$cases->{$t->{issue}} || $targets{$t->{issue}}{$t->{method}}++;
        }
    }
    for my $view (qw(prior all)) {
        $audit{$view}=index_by("$base/$view-audit.csv","issue");
        die 'audit size' unless keys(%{$audit{$view}})==keys(%$cases);
    }
    for my $p (rows("$base/variable-census/paths.csv")) {
        my $issue=$p->{issue};
        my $id=$numeric ? $p->{id} : $p->{method_hash}//$p->{method};
        my $tag="$p->{view}/$p->{mode}";
        die 'mode or view' unless $tag=~m{^(prior|all)/(values|receiver)$};
        die 'key' unless $cases->{$issue} && length($id) && $p->{matches}=~/^[01]$/;
        die 'identity' if %targets && !$targets{$issue}{$id};
        die 'unmatched path' if !$p->{matches} && $p->{steps}!=-1;
        die 'duplicate' if $items{$issue}{$id}{$tag};
        $items{$issue}{$id}{$tag}=[$p->{steps},classify($p)];
        if (exists $p->{points}) {
            my $counts=points($p,[split / /,$p->{transfers}]);
            $edges->{$_}+=$counts->{$_} for grep {$tag eq 'all/receiver'} keys %$counts;
        }
        $items{$issue}{$id}{$tag}[1]{unmapped}=int(!$p->{matches});
        $dist{$issue}{$p->{steps}}++ if $tag eq 'all/receiver';
    }
    my %edits;
    my @depth=$recent ? rows("$base/evaluation/edits.csv") :
        grep {$_->{wave} eq $wave} rows('whole/results/pm-frames/edits.csv');
    for my $e (@depth) {
        my $key=$e->{issue};
        die 'edit' if !$cases->{$key} || $edits{$key}{$e->{id}}++;
        my $d=$recent ? $e->{deep_receiver} : $e->{deep_receiver_before};
        if ($numeric) {
            my $p=$items{$key}{$e->{id}}{'all/receiver'};
            die "$key identity" unless $p && $p->[0]==($d>24?-1:$d);
        }
        die 'distance mismatch' unless ($dist{$key}{$d>24?-1:$d}//0)>0;
        $dist{$key}{$d>24?-1:$d}--;
    }
    for my $issue(sort keys %$cases) {
        my $c=$cases->{$issue};
        my $panel=$numeric || $wave eq 'twentieth' ? $c->{panel} : int(exists $hard{$issue});
        my $hard=$numeric ? $panel : $hard{$issue}//0;
        die 'cohort' if $hard && !$panel;
        my $set=$items{$issue}//{};
        die 'gold' unless keys(%$set)==$c->{gold};
        die 'target count' if %targets && keys(%{$targets{$issue}//{}})!=$c->{gold};
        if (@depth) {
            die 'edits' unless keys(%{$edits{$issue}//{}})==$c->{gold};
            die 'edit distances' if grep {$_} values %{$dist{$issue}//{}};
        }
        for my $view (qw(prior all)) {
            my $a=$audit{$view}{$issue};
            die 'audit' unless $a && $a->{gold}==$c->{gold};
            for my $mode (qw(values receiver)) {
                my %tot=map {$_=>0} @metrics;
                for my $r (values %$set) {
                    die 'incomplete paths' unless keys(%$r)==4;
                    my ($d,$v)=@{$r->{"$view/$mode"}};
                    if ($d>0) {
                        for my $key ("all/$mode","$view/receiver") {
                            die 'nonmonotone' unless $r->{$key}[0]>0 && $r->{$key}[0]<=$d;
                        }
                    }
                    $v->{extendedRoots}=int($d>0 && $r->{"prior/$mode"}[0]<0);
                    $v->{extendedReceiver}=int($d>0 && $r->{"$view/values"}[0]<0);
                    $tot{$_}+=$v->{$_} for @metrics;
                }
                die 'path count' unless $tot{reached}==$a->{$mode.'_targets'};
                die 'mapping' unless $tot{unmapped}+$a->{declared_targets}==$c->{gold};
                push @{$result{"$view,$mode"}},[$issue,$panel,\%tot,$hard];
            }
        }
    }
    return \%result;
}

sub run {
    my ($wave,$kind)=@_;
    if ($wave eq 'named' && $kind eq 'endpoints') {
        my %edges;
        for my $w(qw(thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth)) {
            inspect_wave($w,\%edges);
        }
        print "edge,source,target,occurrences\n";
        print "$_,$edges{$_}\n" for sort keys %edges;
        return;
    }
    die 'arguments' unless $sizes{$wave} && $kind=~/^(summary|detail)$/;
    my %edges;
    my $groups=inspect_wave($wave,\%edges);
    if ($kind eq 'detail') {
        print join(',',qw(wave view mode issue panel difficult),@metrics),"\n";
        for my $g(sort keys %$groups) {
            for my $r (@{$groups->{$g}}) {
                print join(',',$wave,$g,@$r[0,1,3],@{$r->[2]}{@metrics}),"\n";
            }
        }
        return;
    }
    print join(',',qw(wave view mode group unit count),@metrics),"\n";
    for my $g(sort keys %$groups) {
        for my $mask (qw(intake panel difficult)) {
            my @list=map {$_->[2]} grep {$mask eq 'intake' || $_->[$mask eq 'panel'?1:3]} @{$groups->{$g}};
            for my $unit (qw(targets reports)) {
                my $n=$unit eq 'targets' ? sum0(map {$_->{edits}} @list) : scalar @list;
                my @x;
                for my $k (@metrics) {
                    push @x,sum0(map {$unit eq 'targets' ? $_->{$k} : int($_->{$k}>0)} @list);
                }
                print join(',',$wave,$g,$mask,$unit,$n,@x),"\n";
            }
        }
    }
}
unless (caller) {
    die 'usage: wave summary|detail' unless @ARGV==2;
    run(@ARGV);
}
1;
