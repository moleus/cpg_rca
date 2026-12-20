use strict;
use warnings;
use List::Util qw(sum0);

my @rules=('initialized');
for my $gate (qw(n10 n100 n1000 permille1 permille10 permille100 all)) {
    push @rules,map {$_.'_'.$gate} qw(stored supplied);
}
sub choose {
    my ($rule,$info)=@_;
    return $rule if $rule eq 'initialized';
    my ($model,$gate)=$rule=~/^(stored|supplied)_(n\d+|permille\d+|all)$/ or die $rule;
    my $count=$info->{$model eq 'stored'?'store':'argument'};
    die "producer count" unless defined $count && $count>=0 && $count<=$info->{pool};
    return 'initialized' if !$count;
    return 'initialized' if $gate=~/^n(\d+)$/ && $count>$1;
    return 'initialized' if $gate=~/^permille(\d+)$/ && 1000*$count>$1*$info->{pool};
    return $model;
}
sub hit {$_[0]>0 && $_[0]<=10 ? 1:0}
sub select_rule {
    my ($train,$held)=@_;
    my ($best,$top);
    die "empty training" unless @$train;
    for my $r (@$train) {
        die "seen repository" if $held->{$r->{repo}};
    }
    for my $rule (@rules) {
        my $n=sum0(map {hit($_->{rank}{choose($rule,$_->{inputs})})} @$train);
        if (!defined($best) || $n>$top) {
            ($best,$top)=($rule,$n);
        }
    }
    return $best;
}
return 1 if caller;
my (%seen,%group,@rows);
my %counts=(ninth=>32,tenth=>41,eleventh=>45,twelfth=>26);
for my $wave (qw(ninth tenth eleventh twelfth)) {
    open my $h,'<',"whole/results/$wave/all-audit.csv" or die $!;
    chomp(my $header=<$h>);
    my @cols=split /,/,$header;
    my $n=0;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "$wave line $." unless @v==@cols;
        my %r;
        @r{@cols}=@v;
        next unless $r{primary};
        my ($key,$repo)=@r{qw(issue repo)};
        die $key if $seen{$key}++ || ($group{$repo}//=$wave) ne $wave;
        my (%inputs,%rank);
        for my $k (qw(pool store argument)) {
            die "$key $k" unless $r{$k}=~/^\d+$/;
            $inputs{$k}=0+$r{$k};
        }
        die $key if $inputs{argument}>$inputs{store} || $inputs{store}>$inputs{pool};
        for my $m (qw(initialized stored supplied)) {
            die "$key $m" unless $r{$m}>0 && $r{$m}<=$r{pool};
            $rank{$m}=0+$r{$m};
        }
        for my $model (qw(stored supplied)) {
            my $which=choose($model.'_all',\%inputs);
            die "$key zero bonus" unless $rank{$model}==$rank{$which};
        }
        push @rows,{issue=>$key,repo=>$repo,wave=>$wave,inputs=>\%inputs,rank=>\%rank};
        $n++;
    }
    die "$wave $n" unless $n==$counts{$wave};
}
my @train=grep {$_->{wave} ne 'twelfth'} @rows;
my %fold;
my %last=map {$_=>1} grep {$group{$_} eq 'twelfth'} keys %group;
my $forward=select_rule(\@train,\%last);
print join(',',qw(wave issue repo pool store argument),@rules,qw(selected model rank)),"\n";
for my $r (@rows) {
    my $repo=$r->{repo};
    my $selected=$last{$repo}?$forward:
        ($fold{$repo}//=select_rule([grep {$_->{repo} ne $repo} @train],{$repo=>1}));
    my $model=choose($selected,$r->{inputs});
    print join(',',@$r{qw(wave issue repo)},@{$r->{inputs}}{qw(pool store argument)},
        (map {$r->{rank}{choose($_,$r->{inputs})}} @rules),$selected,$model,$r->{rank}{$model}),"\n";
}
