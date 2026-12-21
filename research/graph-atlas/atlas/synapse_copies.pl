use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA;
use Time::HiRes qw(usleep);

die 'expected bare Synapse mirror' unless @ARGV==1 && -d $ARGV[0];
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $audit=index_by("whole/results/eleventh/all-audit.csv",'issue');
my @flags=qw(scratch other identical_elsewhere same_tail equal_tail different_tail);
print join(',',qw(issue primary java),@flags,qw(declarations boundMethods sourceInvocations unvisitedSites)),"\n";
my $cases=0;
for my $t (rows("results/eleventh-census.csv")) {
    next unless $t->{repo} eq 'synapse';
    my $k=$t->{issue};
    my $r=delete $audit->{$k};
    my (%files,%blobs,%tail,%stats);
    my $hash=Digest::SHA->new(256);
    open my $h,'-|','git','-C',$ARGV[0],'ls-tree','-rz','--full-tree',$t->{parent} or die $!;
    {
        local $/="\0";
        while (<$h>) {
            chomp;
            next unless /\.java\z/;
            die $k unless /^100(?:644|755) blob ([a-f0-9]{40})\t(.*)\z/s;
            my ($sha,$name)=($1,$2);
            $files{$name}=$sha;
            if ($name !~ m{^scratch/}) {
                $blobs{$sha}=1;
                $tail{$1}{$sha}=1 if $name =~ m{/(org/apache/synapse/.+\.java)\z};
            }
        }
        close $h or die $k;
    }
    for my $name (sort keys %files) {
        my $sha=$files{$name};
        $hash->add("$sha  $name\n");
        if ($name !~ m{^scratch/}) {
            $stats{other}++;
            next;
        }
        $stats{scratch}++;
        $stats{identical_elsewhere}++ if $blobs{$sha};
        next unless $name =~ m{/(org/apache/synapse/.+\.java)\z};
        my $matches=$tail{$1} or next;
        $stats{same_tail}++;
        $stats{$matches->{$sha} ? 'equal_tail' : 'different_tail'}++;
    }
    die "$k manifest" unless $hash->hexdigest eq $t->{java_manifest_sha256} &&
        $r->{manifest} eq $t->{java_manifest_sha256} && keys(%files)==$r->{parsed};
    print join(',',$k,$r->{primary},$r->{parsed},(map { $stats{$_}//0 } @flags),
        @$r{qw(declarations boundMethods sourceInvocations unvisitedSites)}),"\n";
    $cases++;
    usleep 80000;
}
die 'case count' unless $cases==32;
