use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum0);

sub replay {
    my ($name,@args)=@_;
    open my $h,'-|',$^X,"$FindBin::Bin/$name.pl",@args or die $!;
    open my $p,'<',"results/$name.csv" or die $!;
    local $/;
    ok(<$h> eq <$p>,"$name replay");
    close $h or die $!;
}
SKIP: {
    skip 'archive path required for report replay',1 unless $ENV{ARCHIVE_INPUTS};
    replay('activation49',$ENV{ARCHIVE_INPUTS});
}
replay('recent49');
my $all=index_by('results/activation49.csv',qw(wave issue));
is(scalar keys %$all,626);
is(scalar(grep {$_->{triggered}} values %$all),46);
is(scalar(grep {$_->{wave} eq 'twentyfirst' && $_->{triggered}} values %$all),5);
is(scalar(grep {!$_->{recentDifficult} && ($_->{registered} ne '' || $_->{ceiling} ne '')} values %$all),0);
my @r=rows('results/recent49.csv');
my %projects=map {$_->{repo}=>1} @r;
is(scalar @r,18);
is(scalar keys %projects,11);
is_deeply([map {my $f=$_; sum0(map {$_->{$f}} @r)}
    qw(edits hit rule shortField shortLocal short deep long hitOrField hitOrShort hitOrDeep
       hitOrRule combined dated zoned shared traceTime)],[39,6,3,7,1,8,10,2,8,9,10,7,11,76,0,0,0]);
for my $f(qw(hitOrField hitOrShort hitOrDeep hitOrRule combined)) {
    is(scalar(grep {$_->{$f}!~/^[01]$/ || $_->{$f}<$_->{hit}} @r),0,$f);
}
is_deeply([sort map {$_->{issue}} grep {$_->{rule} && !$_->{hit}} @r],['EAGLE-471']);
is_deeply([sort map {$_->{issue}} grep {$_->{long} && !$_->{hitOrShort}} @r],['STRATOS-849']);
is(scalar(grep {!$_->{combined} && $_->{schema}} @r),5);
is(scalar(grep {!$_->{combined} && $_->{wsdl}} @r),3);
done_testing;
