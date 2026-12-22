use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA;
use List::Util qw(sum);

my ($roots,$membership,$summary,$links)=@ARGV;
die 'expect roots membership counts links' unless @ARGV==4;
my $pins=index_by('results/github59.csv','prefix');
my $membership_by=index_by($membership,'prefix');
my $stats=index_by($summary,'prefix');
die 'projects' unless keys(%$pins)==18 && keys(%$stats)==18 && keys(%$membership_by)==18;
my (%seen,%families,%prior,%old,%revs,%issues,%counts,%digest);
for my $r (rows('results/twentysecond-roots.csv')) {
    $old{$r->{root}}=1;
    $prior{lc $r->{repo}}=1;
}
for my $r (rows($roots)) {
    my ($k,$root)=@$r{qw(prefix root)};
    my $p=$pins->{$k} or die 'unknown root';
    die "root $k" unless $r->{wave} eq 'twentythird' && $r->{repo} eq $p->{repo}
        && $p->{revision} eq $r->{pin} && $root=~/^[0-9a-f]{40}$/ && !$seen{$k}{$root}++;
    ++$families{$root};
}
for my $k (keys %$pins) {
    $digest{$k}=Digest::SHA->new(256);
}
for my $l (rows($links)) {
    my ($issue,$repo,$parent,$fix,$time)=@$l{qw(issue repo parent fix committed)};
    die $issue unless $issue=~/^(GH[A-Z0-9]+)-([1-9]\d*)$/;
    my ($k,$n)=($1,$2);
    die $issue unless $pins->{$k} && $pins->{$k}{repo} eq $repo && $n>($issues{$k}//0)
        && $fix=~/^[a-f0-9]{40}$/ && $parent=~/^[a-f0-9]{40}$/ && $fix ne $parent
        && !$revs{$k}{$fix}++ && $time=~/^[1-9]\d*$/;
    $issues{$k}=$n;
    ++$counts{$k};
    $digest{$k}->add(join(',', $issue,$repo,$parent,$fix,$time)."\n");
}
print "prefix,repo,commits,roots,knownRoots,sharedRoots,knownName,earlier,peer,archive,unique,eligible,sha256\n";
for my $k (sort keys %$pins) {
    my $p=$pins->{$k};
    my $s=$stats->{$k} or die $k;
    my $m=$membership_by->{$k} or die $k;
    my @rr=keys %{$seen{$k}};
    my @overlap=@$m{qw(earlier peer archive)};
    my @numbers=(@overlap,@$s{qw(commits single mentions ambiguous excluded unique repeated)},$m->{commits});
    die "counts $k" if grep {!/^\d+$/} @numbers;
    die "mismatch $k" unless @rr && $m->{repo} eq $p->{repo} && $s->{repo} eq $p->{repo}
        && $s->{commits}==$m->{commits} && $s->{commits}>=$s->{single}+@rr
        && $s->{single}>=$s->{mentions} && $s->{mentions}>=sum(@$s{qw(ambiguous excluded unique)})
        && $s->{unique}==($counts{$k}//0);
    my $known=grep {$old{$_}} @rr;
    my $shared=grep {$families{$_}>1} @rr;
    my $alias=int(!!($prior{$p->{repo}} || $prior{$p->{alias}}));
    my $eligible=int($known+$shared+$alias+sum(@overlap)==0);
    print join(',',$k,$p->{repo},$s->{commits},scalar @rr,$known,$shared,$alias,@overlap,
        $s->{unique},$eligible,$digest{$k}->hexdigest),"\n";
}
