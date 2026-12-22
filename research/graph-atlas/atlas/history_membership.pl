use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use LegacyArchive qw(archive_index);
use ApacheFields qw(load_json);

my ($cache,$peer,$wave)=@ARGV;
$wave//='nineteenth';
die "unknown wave" unless $wave=~/^(nineteenth|twentieth)$/ && @ARGV<=3;
die "expected cache and peer ledger" unless defined $peer;
my $archive=archive_index();
my %sets=(archive=>$archive->{rev});
sub register_pairs {
    my ($key,@r)=@_;
    for my $p (@r) {
        for my $f (qw(parent fix)) {
            my $id=$p->{$f};
            die $key unless $id =~ /^[a-f0-9]{40}$/;
            $sets{$key}{$id}=1;
        }
    }
    return scalar @r;
}
die 'peer count' unless register_pairs('peer',rows($peer))==9066;
my $n=0;
for my $w (qw(kafka flink zookeeper external next reserve fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth)) {
    my $name=$w =~ /^(kafka|flink|zookeeper)$/ ? $w : "$w-pairs";
    $n+=register_pairs('earlier',rows("results/$name.csv"));
}
die 'earlier count' unless $n==4962;
if ($wave eq 'twentieth') {
    $n+=register_pairs('earlier',rows('results/nineteenth-pairs.csv'),rows('results/nineteenth-legacy-pairs.csv'));
    die 'previous count' unless $n==5032;
}
my @sets=qw(earlier peer archive);
my $pins=load_json("$wave.json");
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
print "prefix,repo,commits,earlier,peer,archive,full_pairs,partial_pairs,archive_repos\n";
for my $prefix (sort keys %$pins) {
    my ($repo,$id)=@{$pins->{$prefix}};
    my $dir="$cache/$wave/$repo.git";
    die $dir if -s "$dir/info/grafts" || -s "$dir/shallow" || $id !~ /^[0-9a-f]{40}$/;
    open my $h,'-|','git','-C',$dir,'rev-list',$id or die $dir;
    my %matches=map {$_=>0} @sets;
    my $total=0;
    my %shared;
    while (<$h>) {
        chomp;
        die $dir unless /^[a-f0-9]{40}$/;
        ++$total;
        $shared{$_}=1 if $sets{archive}{$_};
        for my $s (@sets) {
            ++$matches{$s} if exists $sets{$s}{$_};
        }
    }
    close $h && $total or die $dir;
    my ($full,$partial,%repos)=(0,0);
    for my $pair (values %{$archive->{issue}}) {
        my ($name,$before,$after)=split m{/},$pair;
        next unless $shared{$before} || $shared{$after};
        $repos{$name}=1;
        if ($shared{$before} && $shared{$after}) {++$full} else {++$partial}
    }
    print join(',',$prefix,$repo,$total,@matches{@sets},$full,$partial,join(' ',sort keys %repos)),"\n";
}
