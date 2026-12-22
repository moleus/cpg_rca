use strict;
use warnings FATAL => 'all';
use Test::More;

use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $x=index_by('results/path-rescue-cases.csv','issue');
my @all=rows('results/miss-contact.csv');
my (%groups,%nested);
my $orders=index_by('results/recurrent-paired.csv','issue');
my %families;
for my $r(@all) {
    my $k=$r->{issue};
    my $p=delete $x->{$k} or die $k;
    is($r->{repo},$p->{repo},$k);
    is($r->{labels},$p->{gold});
    like($r->{patch_sha256},qr/^[0-9a-f]{64}$/);
    ok($r->{labels}>=$r->{direct} && $r->{direct}>0 && $r->{direct}>=$r->{changed_existing});
    is($r->{frame_method}+$r->{frame_span},0);
    $nested{$k}=1 if $r->{direct}<$r->{labels};
    my $named=$r->{log_file} || $r->{frame_file};
    my $text=$named || $r->{log_method};
    my $order=$orders->{$k} or die $k;
    is($order->{family},$p->{family},$k);
    my @family=(1,$order->{base}<=10,$order->{remote}<=10,$text,$text || $order->{remote}<=10);
    $families{$p->{family}}[$_]+=0+$family[$_] for 0..$#family;
    my @v=(1,@$r{qw(labels direct changed_existing logs frames log_file log_method frame_file)},
        $named,$text,!$r->{changed_existing},$r->{frames}>0,$r->{logs}==1,
        $text || $p->{promoted},$text || $p->{any10},$text || $p->{joint10});
    for my $g('all',$p->{overlap},($p->{blind100} ? 'blind' : 'other')) {
        $groups{$g}[$_]+=0+$v[$_] for 0..$#v;
    }
}
is(scalar keys %$x,0);
is_deeply(\%families,{checks=>[21,3,4,1,5],concurrency=>[10,3,3,1,3],conversion=>[40,11,11,4,13],
    dispatch=>[5,1,1,1,1],lifetime=>[16,6,6,4,7],nonmethod=>[1,0,0,0,0],planning=>[15,3,4,0,4],
    recovery=>[11,5,7,3,8],state=>[19,7,8,2,8],uncertain=>[7,0,0,0,0]});
is_deeply([sort keys %nested],[qw(BROOKLYN-313 PIG-1591 WHIRR-363)]);
is_deeply($groups{all},[145,650,647,611,1001,2261,8,4,6,14,16,9,71,50,49,55,95]);
is_deeply($groups{blind},[34,56,55,51,166,665,1,0,1,2,2,2,21,18,2,2,2]);
is_deeply([@{$groups{disjoint}}[0,9..11,14..16]],[101,10,12,4,36,41,60]);
for my $w(qw(fourteenth fifteenth)) {
    my $a=index_by("results/$w-review-audit.csv",'issue');
    for my $r(grep {$_->{wave} eq $w} @all) {
        my $prior=$a->{$r->{issue}} or die $r->{issue};
        is($r->{patch_sha256},$prior->{diff_sha256},$r->{issue}) if $prior->{diff_sha256};
    }
}
done_testing;
