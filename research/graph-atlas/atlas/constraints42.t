use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);
use List::Util qw(sum);

my $path="results/constraints42.csv";
my $rules="whole/constraints42.json";
my $refs=index_by("results/writer-opportunities.csv","issue");
my $probe=index_by($path,"issue");
my @keys=sort keys %{load_json($rules)};
is_deeply([sort keys %$refs],[sort keys %$probe],"all observations");
is(scalar keys %$refs,267,"complete history");
my %n;
for my $k (sort keys %$probe) {
    my $r=$probe->{$k};
    my $prev=$refs->{$k};
    die $k if grep {!/^[01]$/} @$r{@keys};
    die $k if grep {!/^\d+$/} @$r{qw(logs headers frames)};
    die $k unless $r->{wave} eq $prev->{wave};
    my $seen=sum(@$r{@keys})>0;
    $n{$r->{wave} eq 'twentieth' ? 'recent':'old'} += $seen;
    next if !$prev->{difficult} || $r->{wave} eq 'twentieth';
    for my $set ('difficult', $prev->{separate} ? 'separate':()) {
        my $v=$n{$set};
        $v->[0]++;
        $v->[1]+=$seen;
        $v->[2]+=$seen && !$prev->{list_path_bound};
        $v->[3]+=($seen || $prev->{list_path_bound}) ? 1 : 0;
        $v->[4]+=($seen || $prev->{distant}) ? 1 : 0;
        $v->[5]+=($seen && !$prev->{list_path_bound} && $prev->{family} eq 'conversion') ? 1 : 0;
        $n{$set}=$v;
    }
}
is($n{old},20,"active on history");
is($n{recent},1,"active on intake 20");
is_deeply($n{difficult},[145,15,10,117,58,9],"optimistic coverage on history");
is_deeply([@{$n{separate}}[0..4]],[101,9,7,78,40],"historically disjoint");
if (my $w=$ENV{ARCHIVE_INPUTS}) {
    open my $h,'-|',$^X,"atlas/constraints42.pl",$w,$rules or die $!;
    open my $g,'<',$path or die $!;
    local $/;
    is(<$h>,scalar <$g>,"exact probe using pinned field hashes");
    close $g or die $!;
    close $h or die $!;
}
done_testing;
