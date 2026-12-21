use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(production);
use Digest::SHA;
use Time::HiRes qw(usleep);

my ($cache,$wave)=@ARGV;
$wave//='fourteenth';
die "expected mirror root and intake" unless $cache && $wave=~/^(fourteenth|fifteenth)$/;
my $release="whole/results/$wave";
my $pairs=index_by("results/$wave-pairs.csv",'issue');
my $reviews=index_by("$wave-reviews.csv",'issue');
my $recover=$wave eq 'fourteenth' ? index_by("$release/parser-recovery.csv",qw(issue path)) : undef;
my $roots=index_by("$release/root-counts.csv",'issue');
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
print join(',',qw(issue repo hypothesis gold old_pool retrieved initialized logger stack frames files
    assessed_files changed_recoveries diff_sha256)),"\n";
my ($n,$checked)=(0,0);
for my $e (rows("$release/eligibility.csv")) {
    next unless $e->{primary};
    ++$n;
    my $k=$e->{issue};
    my $review=delete $reviews->{$k} or die $k;
    my ($repo,$parent,$fix,$files)=@{$pairs->{$k}}{qw(repo parent fix files)};
    die "$k identity" unless $repo eq $e->{repo} && $roots->{$k}{parent} eq $parent
        && $repo=~/^[a-z0-9-]+$/ && !grep {!/^[a-f0-9]{40}$/} ($parent,$fix);
    my ($sha,$count,$affected)=('',0,0);
    if ($review->{hypothesis} ne 'unassessed') {
        my @git=('git','-C',"$cache/$wave/$repo.git");
        open my $h,'-|',@git,'diff-tree','--no-renames','--diff-filter=M','-r','--name-only','-z',$parent,$fix or die $!;
        my @paths;
        {
            local $/="\0";
            while (<$h>) {
                chomp;
                next unless production($_,$wave);
                die "$k path" unless m{^[\w./-]+$};
                push @paths,$_;
                ++$affected if $recover && $recover->{"$k/$_"};
            }
        }
        close $h or die "$k paths";
        die "$k files" unless @paths==$files && @paths;
        open my $in,'-|',@git,'diff','--no-ext-diff','--no-textconv','--no-renames',
            '--diff-filter=M','--full-index','--unified=0',$parent,$fix,'--',@paths or die $!;
        my $ctx=Digest::SHA->new(256);
        while (<$in>) {
            $ctx->add($_);
            ++$count if /^diff --git /;
        }
        close $in or die "$k diff";
        die "$k diff files" unless $count==$files;
        $sha=$ctx->hexdigest;
        ++$checked;
        usleep 40000;
    }
    print join(',',$k,$repo,$review->{hypothesis},@$e{qw(gold pool retrieved initialized)},
        @{$roots->{$k}}{qw(logger stack frames)},$files,$count,($recover ? $affected : ''),$sha),"\n";
}
die "coverage" if keys %$reviews;
die "fourteenth coverage" if $wave eq 'fourteenth' && ($n!=79 || $checked!=75);
die "fifteenth coverage" if $wave eq 'fifteenth' && ($n!=8 || $checked!=8);
