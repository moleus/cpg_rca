use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha256_hex);
my $s='whole/results/synapse-trial';
my $r='whole/results/return-trial';
my @p=rows("$s/properties.csv");
my @m=rows("$s/managers.csv");
my @c=rows("$r/cache.csv");
my @v=rows("$r/views.csv");
is(scalar @p,32);
is(scalar @m,6);
is(scalar @c,6);
is(scalar @v,8);
my (%logs,%diff,%identities);
for my $t (@p) {
    my $k=join('/',@$t{qw(present same action n)});
    my $fix=$t->{revision} eq 'fix';
    my $present=$t->{present} eq 'true';
    my $here=$t->{same} eq 'true';
    my $append=$fix && $here && $present && $t->{action} eq 'child';
    my $addr=$here?'A':'B';
    my @trace;
    push @trace,'write-A' if $present;
    push @trace,"read-$addr" if $fix;
    push @trace,"write-$addr";
    is($t->{trace},join(' ',@trace));
    is($t->{children},$append?$t->{n}:0);
    is($t->{readback},$append?'same':$here?'list':$present?'same':'missing');
    $logs{$t->{messages_sha256}}++;
    $diff{$k}{join('/',@$t{qw(readback children)})}++;
    ok(!$identities{"$k/$fix"}++);
}
is(scalar keys %logs,1);
is(scalar keys %diff,16);
is_deeply([sort grep {keys(%{$diff{$_}})>1} keys %diff],[qw(true/true/child/1 true/true/child/2)]);
my @bool=qw(false true);
my %captures;
for my $t (@m) {
    my $reuse=$t->{prior}>=0;
    my $updated=$t->{revision} eq 'fix';
    is($t->{reused},$bool[$reuse]);
    is($t->{initializations},1-$reuse);
    is($t->{writes},0+(!$reuse || $updated));
    is($t->{enabled},$bool[!$updated && $t->{prior}==1 ? 1:0]);
}
for my $t (@c) {
    my $changed=$t->{revision} eq 'fix' && $t->{event} eq 'later';
    is($t->{reads},1+$changed);
    is($t->{same},$changed?'false':'true');
    is($t->{current},$changed || $t->{event} eq 'same'?'true':'false');
    $captures{$t->{revision}}.=join(',',cache=>@$t{qw(event same current reads)})."\n";
}
for my $t (@v) {
    my $alias=$t->{revision} eq 'parent' && $t->{all} eq 'false';
    my $throws=$alias && $t->{mutate} eq 'true';
    is($t->{before},$t->{all} eq 'false'?2:3);
    is($t->{after},$t->{before}+$throws);
    is($t->{alias},$alias?'true':'false');
    is($t->{thrown},$throws?'true':'false');
    $captures{$t->{revision}}.=join(',',view=>@$t{qw(all mutate alias before after thrown)})."\n";
}
for my $dir ($s,$r) {
    my $replay=index_by("$dir/replay.csv",'revision');
    is_deeply([sort keys %$replay],[qw(fix parent)]);
    for my $rev (sort keys %$replay) {
        is($replay->{$rev}{runs},2);
        like($replay->{$rev}{source},qr/^[0-9a-f]{64}$/);
        is($replay->{$rev}{output},sha256_hex($captures{$rev})) if $dir eq $r;
    }
    isnt($replay->{parent}{source},$replay->{fix}{source});
    isnt($replay->{parent}{output},$replay->{fix}{output});
}
done_testing;
