use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha256_hex);
use List::Util qw(sum0);

$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $w=shift or die;
my %groups;
for my $r(rows("results/writer-opportunities.csv")) {
    $groups{$r->{wave}}{$r->{issue}}=$r->{repo};
}
for my $v(qw(seventeenth eighteenth nineteenth twentyfirst)) {
    for my $r(rows("results/$v-pairs.csv")) {
        $groups{$v}{$r->{issue}}=$r->{repo};
    }
}
my @kinds=qw(wsdl thrift proto avdl avpr aidl idl raml wadl openapi);
print join(',',qw(wave issue repo parent files java total nonfixture unique),@kinds,'contract_sha256'),"\n";
for my $v(sort keys %groups) {
    my $c=index_by("results/$v-census.csv","issue");
    for my $k(sort keys %{$groups{$v}}) {
        my $r=$c->{$k};
        my ($repo,$parent)=@$r{qw(repo parent)};
        die $k unless $repo eq $groups{$v}{$k} && $parent=~/^[0-9a-f]{40}$/ && $repo=~/^[a-zA-Z0-9_.-]+$/;
        open my $h,'-|','git','-C',"$w/$v/$repo.git",'ls-tree','-rz','--full-tree',$parent or die;
        my ($n,$ok)=(0,0);
        my (%java,%blobs,%schema,%cnt);
        {
            local $/="\0";
            while (<$h>) {
                chomp;
                ++$n;
                next unless /^100(?:644|755) blob ([a-f0-9]{40})\t(.*)$/s;
                my ($hash,$p)=($1,$2);
                if ($p=~/\.java\z/) {
                    $java{$p}=$hash;
                    next;
                }
                my $kind;
                if ($p=~/\.(wsdl|thrift|proto|avdl|avpr|aidl|idl|raml|wadl)\z/i) {
                    $kind=lc $1;
                } elsif ($p=~m{(?:^|/)(?:openapi|swagger)\.(?:json|ya?ml)\z}i) {
                    $kind='openapi';
                } else {
                    next;
                }
                $cnt{$kind}++;
                $schema{$p}=$hash;
                $blobs{$hash}=1;
                ++$ok unless $p=~m{(?:^|/)(?:tests?|it|itests?|src/test[^/]*|examples?|samples?|benchmarks?|fixtures?|demos?)(?:/|$)}i;
            }
        }
        close $h or die "$k tree";
        die "$k census $n" unless $n==$r->{entries} && keys(%java)==$r->{regular_java} &&
            sha256_hex(join '',map {"$java{$_}  $_\n"} sort keys %java) eq $r->{java_manifest_sha256};
        my @types=map {$cnt{$_}//0} @kinds;
        die $k unless sum0(@types)==keys %schema;
        my $sig=sha256_hex(join '',map {"$schema{$_}  $_\n"} sort keys %schema);
        print join(',', $v,$k,$repo,$parent,$n,scalar(keys %java),scalar(keys %schema),$ok,scalar(keys %blobs),@types,$sig),"\n";
    }
}
