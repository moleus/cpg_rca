use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum0);

my $all=index_by("results/service-contracts.csv",qw(wave issue));
my @items=values %$all;
my @types=qw(wsdl thrift proto avdl avpr aidl idl raml wadl openapi);
my %projects;
for my $r (@items) {
    $projects{$r->{repo}}=1;
    die $r->{issue} unless $r->{contract_sha256}=~/^[\da-f]{64}$/ &&
        sum0(@$r{@types})==$r->{total} && $r->{total}>=$r->{unique} &&
        $r->{total}>=$r->{nonfixture} && $r->{total}+$r->{java}<=$r->{files};
}
is(scalar @items,626,"parents");
is(scalar keys %projects,121,"repositories");
is_deeply([map { my $k=$_; sum0(map {$_->{$k}} @items) } qw(files java total nonfixture)],
          [1544269,784627,6870,2768],"files");
sub support {
    my @g=@_;
    return [map { my $k=$_; scalar grep {$_->{$k}} @g } qw(total nonfixture wsdl)];
}
is_deeply(support(@items),[272,244,79],"all");
is_deeply(support(grep {$_->{wave} eq "twentyfirst"} @items),[55,44,32],"last");
my @hard=grep {$_->{difficult} && $_->{wave} ne 'twentieth'} rows('results/writer-opportunities.csv');
my @old=map {$all->{$_->{wave}.'/'.$_->{issue}}} @hard;
is(scalar @old,145,"difficult");
is_deeply(support(@old),[46,41,12],"difficult availability");
is(scalar(grep {!$hard[$_]{registered} && $old[$_]{total}} 0..$#old),35,"misses with a contract path");
is(scalar(grep {!$hard[$_]{list_path_bound} && $old[$_]{total}} 0..$#old),9,"uncovered with a path");
is($all->{'twentyfirst/STRATOS-956'}{wsdl},40,"Stratos revision");
if (my $w=$ENV{ARCHIVE_INPUTS}) {
    open my $h,'-|',$^X,"$FindBin::Bin/service_contracts.pl",$w or die;
    open my $f,'<','results/service-contracts.csv' or die;
    local $/;
    is(<$h>,scalar <$f>,"all pinned trees");
    close $h or die;
}
done_testing;
