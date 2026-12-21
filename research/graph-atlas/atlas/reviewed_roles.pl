use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use List::Util qw(min);
chdir "$FindBin::Bin/.." or die $!;
my $roles=index_by('results/seventeenth-roles.csv',qw(issue id));
my $orders=index_by('results/seventeenth-lines.csv',qw(issue id));
my $edits=index_by('results/seventeenth-edits.csv',qw(issue id));
my $cases=index_by('whole/results/seventeenth/evaluation/cases.csv','issue');
my @scores=qw(prior line_two line_only);
my @views=qw(any substantive remote);
my %view=(
    any=>[qw(behavior support parallel emitter format unrelated)],
    substantive=>[qw(behavior support parallel emitter)],
    remote=>[qw(behavior)]
);
for my $set ($orders,$edits) {
    die "labels" unless join("\n",sort keys %$roles) eq join("\n",sort keys %$set);
}
print join(',',qw(issue view labels retrieved values receiver exact),@scores),"\n";
my %by_case;
for my $key (sort keys %$roles) {
    my $r=$roles->{$key};
    my $q=$r->{issue};
    die $key unless exists $cases->{$q} && length($r->{evidence}) && $orders->{$key}{method} eq $edits->{$key}{method};
    die $key unless grep {$_ eq $r->{role}} @{$view{any}};
    for my $score (@scores) {
        my $rank=$orders->{$key}{$score};
        die $key unless $rank=~/^\d+$/ && $rank>0 && $rank<=$cases->{$q}{pool};
    }
    push @{$by_case{$q}},$key;
}
for my $q (sort keys %$cases) {
    my @all=@{$by_case{$q}};
    die $q unless @all==$cases->{$q}{gold} && min(map {$orders->{$_}{prior}} @all)==$cases->{$q}{initialized};
    for my $name (@views) {
        my %keep=map {$_=>1} @{$view{$name}};
        my @keys=grep {$keep{$roles->{$_}{role}}} @all;
        my @count=(scalar grep {$edits->{$_}{retrieved}} @keys);
        for my $path (qw(all_deep_values all_deep_receiver all_raw_exact)) {
            push @count,scalar grep {$edits->{$_}{$path}>=0} @keys;
        }
        my @ranks;
        for my $score (@scores) {
            push @ranks,@keys ? min(map {$orders->{$_}{$score}} @keys) : '';
        }
        print join(',',$q,$name,scalar(@keys),@count,@ranks),"\n";
    }
}
