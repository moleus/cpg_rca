use strict;
use warnings FATAL => 'all';
use Test::More;
use File::Temp qw(tempdir);
use File::Compare;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

chdir "$FindBin::Bin/.." or die $!;
my $dir=tempdir(CLEANUP=>1);
is(system($^X,"atlas/writer_opportunities.pl",$dir),0);
for my $f (qw(writer-opportunities writer-limits)) {
    is(compare("$dir/$f.csv","results/$f.csv"),0,$f);
}
my $r=index_by("$dir/writer-opportunities.csv","issue");
my $s=index_by("$dir/writer-limits.csv","cohort","group");
is(scalar keys %$r,267);
is(scalar keys %$s,8);
my @models=qw(registered distant soft qualified writers shifted state);
for my $pair ([qw(history historical)],[qw(twentieth recent)]) {
    my ($tag,$source)=@$pair;
    my $ref=index_by("whole/results/state-replay/$source-summary.csv","group","model");
    for my $set (qw(all hard separate_hard)) {
        my $group=$set=~s/hard/difficult/r;
        my $a=$s->{"$tag/$set"};
        for my $m (@models) {
            is_deeply([@$a{qw(n projects)},$a->{$m}],[@{$ref->{"$group/$m"}}{qw(n projects top10)}],"$tag/$set/$m");
        }
        is($a->{need},int((4*$a->{n}+4)/5));
        ok($a->{writer_bound}<=$a->{joint_bound} && $a->{joint_bound}<=$a->{list_path_bound});
    }
}
my @hard=grep {$_->{difficult} && $_->{wave} ne 'twentieth'} values %$r;
is(scalar @hard,145);
for my $a (@hard) {
    my $w=$a->{marked}>0;
    my $v=$a->{touched}>0;
    is($a->{list_path_bound},($v||$w||grep {$a->{$_}} @models)?1:0,$a->{issue});
    ok($a->{random_all}>=0 && $a->{random_all}<=1 && $a->{random_writers}>=0 && $a->{random_writers}<=1);
}
is_deeply([sort map {$_->{issue}} grep {$_->{writer_gain}} @hard],[qw(PIG-174 PIG-2122)]);
is_deeply([sort map {$_->{issue}} grep {$_->{writer_loss}} @hard],[qw(CONTINUUM-1105 ROL-1916)]);
is(scalar grep({!$_->{list_path_bound}} @hard),38);
is(scalar grep({!$_->{list_path_bound} && $_->{family} eq 'conversion'} @hard),12);
is_deeply([@{$s->{'history/hard'}}{qw(writer_bound receiver_bound joint_bound list_path_bound need)}],[87,86,106,107,116]);
is_deeply([@{$s->{'history/separate_hard'}}{qw(list_path_bound need)}],[71,81]);
is_deeply([@{$s->{'twentieth/all'}}{qw(registered soft qualified state writer_loss soft_loss)}],[13,11,11,11,0,2]);
done_testing();
