use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $d='whole/results/nineteenth/evaluation';
my $rank=index_by("$d/edits.csv",qw(issue id));
my $cases=index_by("$d/cases.csv",'issue');
my $methods=index_by('results/nineteenth-edits.csv',qw(issue id));
my $roles=index_by('results/nineteenth-roles.csv',qw(issue id));
my %enclosing=map {join('/',$_->{issue},"$_->{path}:$_->{start}-$_->{end} $_->{method}")=>1}
    grep {$_->{classification} eq 'enclosing_only'} rows('results/enclosing.csv');
my @scores=qw(initialized registered mass_exact mass_wide mass_call mass_data mass_agreement);
my %edits;
for my $key (keys %$methods) {
    my $m=$methods->{$key};
    my $r=delete $roles->{$key} or die $key;
    my $e=$rank->{$key};
    my $issue=$r->{issue};
    my $c=$cases->{$issue};
    die $key unless $c->{primary} && $e->{initialized}==$m->{prior_rank}
        && $m->{all_deep_receiver}==$e->{deep_receiver};
    die "$key role" unless $r->{role}=~/^(behavior|support|incidental|uncertain|unassessed|enclosing)$/
        && length($r->{evidence}) && ($r->{role} eq 'enclosing')==!!$enclosing{"$issue/$m->{method}"};
    push @{$edits{$issue}}, {%$e,category=>$r->{role}};
}
die "mismatch" if keys(%$roles) || keys(%$methods)!=17;
print join(',',qw(family issue view labels nearest_call nearest_receiver),@scores),"\n";
for my $k (sort keys %$cases) {
    my $c=$cases->{$k};
    next unless $c->{primary};
    my @all=@{$edits{$k}};
    die $k unless @all==$c->{gold};
    for my $mode (qw(all direct behavior)) {
        my @e=grep {$mode eq 'all' || ($mode eq 'direct' ? $_->{category} ne 'enclosing' : $_->{category} eq 'behavior')} @all;
        my @distance=map {
            my $field=$_;
            min(grep {$_>=0} map {$_->{$field}} @e) // -1
        } qw(deep_bothcall deep_receiver);
        my @ranks=map {my $f=$_;min(map {$_->{$f}} @e)//''} @scores;
        die "score $k" if $mode eq 'all' && join('/',@ranks) ne join('/',@$c{@scores});
        print join(',',$c->{family},$k,$mode,scalar(@e),@distance,@ranks),"\n";
    }
}
