use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use Digest::SHA qw(sha1_hex);

my $root=$ENV{EIGHTEENTH_INPUTS};
plan skip_all=>"EIGHTEENTH_INPUTS requires the three parent repositories" unless $root;
my $pairs=index_by('results/eighteenth-pairs.csv','issue');
my $cases=index_by('whole/results/eighteenth/evaluation/cases.csv','issue');
my $labels=index_by('results/eighteenth-edits.csv',qw(issue id));
my (%files,%bytes);
sub git_read {
    my ($k,@args)=@_;
    my $repo=$pairs->{$k}{repo};
    open my $h,'-|','git','-C',"$root/$repo.git",@args or die $!;
    binmode $h;
    local $/;
    my $s=<$h>;
    close $h or die "$k @args";
    return $s;
}
sub source {
    my ($k,$sha)=@_;
    return if $sha eq ('0'x40);
    my $path="$root/review/$sha";
    my $s;
    if (-f $path) {
        open my $h,'<:raw',$path or die $!;
        local $/;
        $s=<$h>;
        close $h or die $!;
    } else {
        $s=git_read($k,'cat-file','blob',$sha);
    }
    die "$sha bytes" unless sha1_hex("blob ".length($s)."\0".$s) eq $sha;
    $bytes{$sha}=1;
    return [split /\r?\n/,$s];
}
for my $k (sort keys %$cases) {
    my ($p,$f)=@{$pairs->{$k}}{qw(parent fix)};
    is(git_read($k,'rev-parse',"$f^"),"$p\n","$k direct parent");
    my $diff=git_read($k,qw(diff-tree --no-commit-id --no-renames --no-abbrev -r --raw),$p,$f);
    for my $record (split /\n/,$diff) {
        next unless $record=~/\.java$/ || $record=~m{/META-INF/services/};
        my ($a,$b,$file)=$record=~/^:\d+ \d+ ([a-f0-9]{40}) ([a-f0-9]{40}) [AM]\t(.+)$/ or die $record;
        my ($name)=$file=~m{([^/]+)$};
        die "repeated $name" if $files{$name};
        $files{$name}=[$file,scalar source($k,$a),scalar source($k,$b)];
    }
}
for my $v (values %$labels) {
    my ($path,$name,$lo,$hi)=$v->{method}=~m{^(.*/([^/]+\.java)):(\d+)-(\d+) } or die $v->{method};
    my ($file,$old,$new)=@{$files{$name}};
    is($file,$path,$v->{issue});
    ok($old && $new && $lo>0 && $hi<=$#$old+1);
}
is(scalar keys %bytes,34,'versions including tests, providers and registrations');
my $k='TUSCANY-2229';
for my $name (qw(BaseConfigurationBuilderImpl CompositeBuilderImpl)) {
    my $file="modules/assembly/src/main/java/org/apache/tuscany/sca/assembly/builder/impl/$name.java";
    my $sha=git_read($k,'rev-parse',"$pairs->{$k}{parent}:$file");
    chomp $sha;
    $files{"$name.java"}=[$file,scalar source($k,$sha)];
}
sub site {
    my ($name,$before,$after)=@_;
    for my $side (1,2) {
        my $want=$side==1 ? $before : $after;
        next unless $want;
        for my $n (sort {$a <=> $b} keys %$want) {
            like($files{"$name.java"}[$side][$n-1],$want->{$n},"$name $side line $n");
        }
    }
}
site('DeploymentServlet',{214=>qr/catch \(IOException/,215=>qr/SC_BAD_REQUEST/},
    {214=>qr/catch \(IllegalArgumentException/,218=>qr/SC_INTERNAL_SERVER_ERROR.*initCause/});
site('OpenFont',{564=>qr/j - 0xF000/,606=>qr/unicodeMappings\.add/},
    {560=>qr/mapSymbol\(/,605=>qr/mapSymbol\(/,722=>qr/void mapSymbol\(/});
site('DefaultDataBindingExtensionPoint',{244=>qr/setLogical\(faultType\)/},{244=>qr/faultType.getLogical\(\)/});
site('XML2JavaBeanTransformer',{87=>qr/javaType\.newInstance/},{95=>qr/getConstructor.*String\.class/});
site('HeuristicPojoProcessor',{156=>qr/Context\.class/,182=>qr/Context\.class/,210=>qr/setters\.contains/,
    222=>qr/type\.getProperties\(\)\.add\(createProperty/,508=>qr/setXSDType/},
    {159=>qr/others\.add/,187=>qr/others\.add/,215=>qr/others\.contains/});
site('BaseConfigurationBuilderImpl',{303=>qr/monitor\.problem/,332=>qr/getImplementation\(\)\.getProperties\(\)/,
    338=>qr/setXSDType/,394=>qr/getXSDElement.*getXSDType/,395=>qr/No type specified/});
site('CompositeBuilderImpl',{91=>qr{/\*if},93=>qr/void problem/,114=>qr{\*/}});
my $services="org.apache.tuscany.sca.databinding";
for my $spec (['PullTransformer','Exception2OMElement'],['PullTransformer','OMElement2Exception'],
              ['DataBinding','JavaExceptionDataBinding']) {
    my ($kind,$name)=@$spec;
    my ($file,$old,$new)=@{$files{"$services.$kind"}};
    ok(!grep(/\.\Q$name\E;/,@$old));
    is(scalar grep(/\.\Q$name\E;/,@$new),1);
    ok(!$files{"$name.java"}[1] && $files{"$name.java"}[2]);
}
is(scalar keys %bytes,36);
done_testing;
