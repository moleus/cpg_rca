package RouteSlots;
use strict;
use warnings;
use Exporter 'import';
use List::Util qw(max);
use ReportChannels qw(terms contains_terms);
our @EXPORT_OK=qw(select_slots evaluate_slots);

sub offer {
    my ($winning,$tag,$i,@score)=@_;
    my $old=$winning->{$tag};
    if ($old) {
        for my $j (0..$#score) {
            return if $score[$j]<$old->{score}[$j];
            last if $score[$j]>$old->{score}[$j];
            if ($j==$#score) {
                $old->{i}=undef;
                return;
            }
        }
    }
    $winning->{$tag}={i=>$i,score=>\@score};
}

sub select_slots {
    my ($rows,$query)=@_;
    my (%files,%freq,%stems,%winners,%selected);
    for my $r (@$rows) {
        $freq{$r->[2]}++;
        my ($file)=$r->[2]=~/^(.+\.java):/ or die $r->[2];
        $files{$file}=1 if $r->[15];
    }
    for my $i (0..$#$rows) {
        my $r=$rows->[$i];
        my ($id,$method,$prod,$prior,$role,$deep,$exact)=@$r[1,2,3,4,15,18,20];
        next unless $prod && !$role && $id=~/^\d+$/ && $freq{$method}==1;
        my ($file,$name)=$method=~/^(.+\.java):\d+-\d+ (.+)$/ or die $method;
        my $base=length($prior)?0+$prior:0;
        my $path=($deep>0 && $exact>0)?1:0;
        my $d=$path?-$exact:0;
        $stems{$file}//=do {
            my ($stem)=$file=~m{(?:^|/)([^/]+)\.java$};
            contains_terms($query,terms($stem));
        };
        if (contains_terms($query,terms($name))) {
            offer(\%winners,'method',$i,$path,$base,$d);
        }
        if ($stems{$file}) {
            offer(\%winners,'class',$i,$path,$base,$d);
        }
        if ($path && !$files{$file}) {
            offer(\%winners,'route',$i,$base,$d,-$deep);
            offer(\%winners,'near',$i,$d,-$deep,$base);
        }
    }
    for my $tag (sort keys %winners) {
        my $i=$winners{$tag}{i};
        $selected{$tag}=$i if defined $i;
    }
    return \%selected;
}

sub evaluate_slots {
    my ($rows,$slots,$targets)=@_;
    my (%freq,%hit);
    $freq{$_->[2]}++ for @$rows;
    my @base=map {length($_->[4])?0+$_->[4]:0} @$rows;
    for my $i (0..$#$rows) {
        my $name=$rows->[$i][2];
        $hit{$i}=1 if $targets->{$name} && $freq{$name}==1;
    }
    my %result=(mapped=>scalar keys %hit,pool=>scalar @$rows);
    my %variants=(initialized=>[],names=>[qw(method class)],path=>['route'],
        nearest=>['near'],joint=>[qw(method class route)],near_joint=>[qw(method class near)]);
    for my $mode (sort keys %variants) {
        my %ids=map {$slots->{$_}=>1} grep {exists $slots->{$_}} @{$variants{$mode}};
        my @promoted=grep {$hit{$_}} keys %ids;
        my $best=max(@base[@promoted ? @promoted : keys %hit]);
        my $rank=0;
        if (defined $best) {
            for my $i (0..$#base) {
                next if @promoted && !$ids{$i};
                $rank++ if $base[$i]>=$best || (!@promoted && $ids{$i});
            }
        }
        $result{$mode}=$rank;
        $result{$mode.'_n'}=scalar keys %ids;
        $result{$mode.'_correct'}=scalar @promoted;
    }
    return \%result;
}

1;
