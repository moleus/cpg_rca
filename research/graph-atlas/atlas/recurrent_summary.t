use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

for my $name (qw(summary paired)) {
    open my $h,'-|',$^X,"$FindBin::Bin/recurrent_summary.pl",$name eq 'paired'?'details':'' or die $!;
    open my $ref,'<',"results/recurrent-$name.csv" or die $!;
    is_deeply([<$h>],[<$ref>],$name);
    ok(close $h,'completed');
}
my $prior=index_by('results/distance-summary.csv',qw(group model metric));
my $s=index_by('results/recurrent-summary.csv',qw(group model metric));
my $p=index_by('results/recurrent-paired.csv','issue');
my $raw=index_by('whole/results/recurrent-transfer/cases.csv',qw(issue model));
is(scalar keys %$p,228);
is(scalar keys %$s,340);
for my $key (sort keys %$s) {
    my $g=$s->{$key};
    my $ref=$s->{"$g->{group}/$g->{model}/$g->{reference}"};
    if ($g->{metric} eq 'oracle') {
        is($g->{losses},0);
        next;
    }
    is($ref->{top10}+$g->{gains}-$g->{losses},0+$g->{top10},$key);
    cmp_ok($g->{gains}+$g->{losses},'<=',$g->{moved});
    cmp_ok($g->{top10},'<=',$s->{"$g->{group}/all/oracle"}{top10});
    next unless $g->{metric}=~/^(remote|base)$/ && exists $prior->{$key};
    my @cols=qw(reports projects need top10 top100 threshold gains losses project_p);
    is_deeply([@$g{@cols}],[@{$prior->{$key}}{@cols}],$key);
}
my @extra;
for my $k (sort keys %$p) {
    my $r=$p->{$k};
    my @cols=qw(base penalty reward rare_data combined shuffled remote remote_penalty);
    is_deeply([@$r{@cols}],[@{$raw->{"$k/registered"}}{@cols}],$k);
    cmp_ok($r->{all_orders},'<=',$r->{earlier});
    push @extra,$k if $r->{earlier}>10 && $r->{all_orders}<=10;
    next unless $r->{reports}==1;
    is($r->{penalty},$r->{base});
    is($r->{remote_penalty},$r->{remote});
}
is_deeply(\@extra,['LENS-703']);
my $lens=index_by('whole/results/recurrent-transfer/edits.csv',qw(issue model id))->{'LENS-703/registered/4651'};
is_deeply([@$lens{qw(peers exposure routes rare remote remote_penalty)}],[0,0,0,0,11,10]);
is($s->{'remote/registered/penalty'}{top10},37);
is($s->{'remote/registered/remote_penalty'}{top10},44);
is($s->{'history/registered/penalty'}{top10},72);
is($s->{'remote/all/oracle'}{top10},52);
done_testing;
