use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum min max);

my @waves=qw(twelfth thirteenth fourteenth);
my @models=qw(initialized flow mass boundary);
my @fields=qw(file pair name directory);
my @counts=qw(reports hits);
for my $unit (@fields) {
    push @counts,map { $unit.'_'.$_ } qw(distinct touch missed_touch repeated_miss movable_miss exposed_hit);
}
my %groups;
sub units {
    my ($key)=@_;
    my ($file,$name)=$key=~/^(.+\.java):\d+-\d+ (.+)$/;
    die $key unless defined $name;
    (my $dir=$file)=~s{[^/]+$}{};
    return (file=>$file,pair=>"$file $name",name=>$name,directory=>$dir);
}
for my $wave (@waves) {
    my $base="whole/results/any-edit/$wave";
    my $audit=index_by("whole/results/$wave/all-audit.csv",'issue');
    my $cases=index_by("$base/cases.csv",'issue');
    my $cut=index_by("$base/cutoffs.csv",qw(issue model));
    my (%targets,%top);
    for my $t (rows("whole/results/$wave/targets.tsv.gz")) {
        $targets{$t->{issue}}{$t->{method}}=1;
    }
    for my $r (rows("$base/top.tsv")) {
        my $k=$r->{issue};
        die "target $k" unless $r->{target}==($targets{$k}{$r->{method}}//0);
        push @{$top{"$k/$r->{model}"}},$r;
    }
    for my $k (sort keys %$audit) {
        next unless $audit->{$k}{primary};
        my $ref=delete $cases->{$k};
        die "$k missing" unless $ref && $ref->{initialized}==$audit->{$k}{initialized}
            && keys(%{$targets{$k}})==$ref->{gold} && $ref->{mapped}==$ref->{gold};
        my @edits=map {+{units($_)}} keys %{$targets{$k}};
        for my $m (@models) {
            my $c=delete $cut->{"$k/$m"};
            my $list=delete $top{"$k/$m"};
            die "crossing tie $k $m" unless $c->{last}==10 && @$list==10;
            die "$k $m rank" unless $ref->{$m}==$c->{rank} && $c->{pool}==$ref->{pool};
            my %id;
            for my $r (@$list) {
                die "slot $k" if $id{$r->{id}}++ || $r->{score}<$c->{tenth}
                    || $r->{rank}!=grep {$_->{score}>=$r->{score}} @$list;
                %$r=(%$r,units($r->{method}));
            }
            my @success=map {$_->{rank}} grep {$_->{target}} @$list;
            my $hit=0+!!@success;
            die "$k hit" unless ($hit ? min(@success)==$ref->{$m} : $ref->{$m}>10);
            my %row=(reports=>1,hits=>$hit);
            for my $u (@fields) {
                my %peak;
                for my $r (@$list) {
                    my $x=$r->{$u};
                    $peak{$x}=max($peak{$x}//$r->{score},$r->{score});
                }
                my $touch=0+!!grep {exists $peak{$_->{$u}}} @edits;
                my @lower=grep {$_->{score}<$peak{$_->{$u}}} @$list;
                my $prefix=$u.'_';
                $row{$prefix.'distinct'}=keys %peak;
                $row{$prefix.'touch'}=$touch;
                $row{$prefix.'missed_touch'}=$touch*(1-$hit);
                $row{$prefix.'repeated_miss'}=(keys(%peak)<10)*(1-$hit);
                $row{$prefix.'movable_miss'}=(0+!!@lower)*(1-$hit);
                $row{$prefix.'exposed_hit'}=$hit*(!grep {$_->{target} && $_->{score}==$peak{$_->{$u}}} @$list);
            }
            my @labels=($wave,'pooled');
            push @labels,"$wave/outside" if $audit->{$k}{outside};
            for my $group (@labels) {
                $groups{$group}{$m}{$_}+=$row{$_} for @counts;
            }
        }
    }
    die "spare $wave" if keys(%$cases) || keys(%$cut) || keys(%top);
}
print join(',',qw(group model),@counts),"\n";
for my $g (@waves,'pooled',map {"$_/outside"} @waves) {
    for my $m (@models) {
        print join(',',$g,$m,@{$groups{$g}{$m}}{@counts}),"\n";
    }
}
