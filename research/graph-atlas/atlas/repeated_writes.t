use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use WriterLines qw(line_counts);
my %e=(reader=>1,writer=>2,kind=>'same',read_line=>9,write_line=>4,read_getter=>7,write_getter=>7);
my @events=(\%e,\%e,{%e,read_line=>10,write_line=>6},{%e,read_getter=>5,kind=>'different'});
is_deeply(line_counts(\@events),{same=>{2=>1},different=>{2=>1}},'deduplicate and separate sites');
push @events,{%e,write_line=>6};
is(line_counts(\@events)->{same}{2},2,'two source lines');
ok(!eval {line_counts([{%e,kind=>'different'}]);1},'bad declaration');
my $all=index_by("results/repeated-writes.csv",qw(issue arm));
is(scalar keys %$all,56,'four complete orders per report');
for my $w (qw(seventeenth eighteenth)) {
    my $d="whole/results/$w";
    my %prior=map {$_->{issue}=>$_->{rank}} grep {$_->{model} eq 'initialized'} rows("$d/evaluation/ranks.csv");
    my $cases=index_by("$d/all-audit.csv",'issue');
    is(scalar keys %prior,$w eq 'seventeenth'?10:4,'baseline coverage');
    for my $k (sort keys %prior) {
        is($all->{"$k/base"}{first},$prior{$k},"$k baseline");
        for my $a (qw(base same repeated different)) {
            my $r=$all->{"$k/$a"};
            die $k unless $r->{wave} eq $w && $r->{pool}==$cases->{$k}{pool} &&
                $r->{edits}==$cases->{$k}{gold} && $r->{receipt}=~/^[0-9a-f]{64}$/ &&
                $r->{first}>0 && $r->{first}<=$r->{pool} && ($r->{first}<=10)==$r->{top10};
            is($r->{first},$k eq 'TUSCANY-2229' && $a ne 'base'?1:$prior{$k},"$k $a");
        }
    }
}
my $r=$all->{'TUSCANY-2229/repeated'};
is_deeply([@$r{qw(maximum leaders promoted)}],[3,13945,3],'three writes, three repeated writers');
is($all->{'TUSCANY-2229/different'}{leaders},13945,'negative control');
done_testing;
